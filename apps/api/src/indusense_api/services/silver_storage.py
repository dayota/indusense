"""DDL Silver approuvée et stockage relationnel dans le schéma de la version."""
import io
import json
import re
import math
from decimal import Decimal
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from alembic.migration import MigrationContext
from alembic.operations import Operations, ops

from indusense_ingestion.silver_engine import safe
from indusense_ingestion.silver_contracts import digest
from indusense_ingestion.silver_privacy import output_columns
from .. import catalog as db
from . import model_database


class NativeType(sa.types.UserDefinedType):
    cache_ok = True
    def __init__(self, declaration): self.declaration = declaration
    def get_col_spec(self, **kwargs): return self.declaration


def data_table(spec, metadata, schema):
    columns=[sa.Column(item['target_name'], JSONB() if item['silver_type']=='JSONB' else sa.JSON() if item['silver_type']=='JSON' else NativeType(item['silver_type']),
                       nullable=False if item['target_name'] in spec['primary_key'] else item['nullable']) for item in output_columns(spec)]
    columns += [sa.Column('_row_id',sa.Uuid,nullable=False,unique=True),sa.Column('_run_id',sa.Uuid,nullable=False),sa.Column('_quality',JSONB,nullable=False)]
    return sa.Table(spec['name'],metadata,*columns,sa.PrimaryKeyConstraint(*spec['primary_key']),schema=schema)


def technical(schema):
    m=sa.MetaData(schema=schema)
    lineage=sa.Table('_lineage',m,sa.Column('row_id',sa.Uuid,primary_key=True),sa.Column('table_name',sa.Text,nullable=False),
        sa.Column('sources',JSONB,nullable=False),sa.Column('state',sa.String(16),nullable=False),sa.Column('canonical_id',sa.Uuid))
    quarantine=sa.Table('_quarantine',m,sa.Column('row_id',sa.Uuid,primary_key=True),sa.Column('table_name',sa.Text,nullable=False),
        sa.Column('candidate',JSONB,nullable=False),sa.Column('errors',JSONB,nullable=False),sa.Column('state',sa.String(16),nullable=False),
        sa.Column('reason',sa.Text),sa.Column('resolved_at',sa.DateTime(timezone=True)))
    changes=sa.Table('_transformations',m,sa.Column('id',sa.Uuid,primary_key=True),sa.Column('row_id',sa.Uuid,nullable=False),
        sa.Column('table_name',sa.Text,nullable=False),sa.Column('changes',JSONB,nullable=False),
        sa.Column('created_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()))
    decisions=sa.Table('_decisions',m,sa.Column('id',sa.Uuid,primary_key=True),sa.Column('row_id',sa.Uuid,nullable=False),
        sa.Column('table_name',sa.Text,nullable=False),sa.Column('action',sa.Text,nullable=False),sa.Column('reason',sa.Text,nullable=False),
        sa.Column('changes',JSONB,nullable=False),sa.Column('created_at',sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()))
    receipt=sa.Table('_receipt',m,sa.Column('seal',sa.String(64),primary_key=True),sa.Column('run_id',sa.Uuid,nullable=False),sa.Column('report',JSONB,nullable=False))
    return {'lineage':lineage,'quarantine':quarantine,'transformations':changes,'decisions':decisions,'receipt':receipt}


def tracking_tables():
    tables=[]
    for source in (db.silver_preparations,db.silver_executions):
        table=source.to_metadata(sa.MetaData(),schema='versionning')
        for constraint in list(table.foreign_key_constraints):
            table.constraints.remove(constraint)
            for element in constraint.elements:table.foreign_keys.discard(element)
        tables.append(table)
    return tables


def migration_operations(config,schema):
    from sqlalchemy.dialects.postgresql import dialect
    quote=dialect().identifier_preparer.quote
    operations=[ops.ExecuteSQLOp(f'CREATE SCHEMA IF NOT EXISTS {quote(schema)}')]
    for table in tracking_tables():
        operation=ops.CreateTableOp.from_table(table);operation.if_not_exists=True;operations.append(operation)
    metadata=sa.MetaData()
    for spec in config['tables']:data_table(spec,metadata,schema)
    operations += [ops.CreateTableOp.from_table(table) for table in list(technical(schema).values())+list(metadata.tables.values())]
    for spec in config['tables']:
        for relation in spec['foreign_keys']:
            operations.append(ops.CreateForeignKeyOp('fk_'+digest([spec['name'],relation])[:16],spec['name'],relation['references_table'],
                relation['columns'],relation['references_columns'],source_schema=schema,referent_schema=schema,
                deferrable=True,initially='DEFERRED',match=relation['match'].upper()))
    return operations


def sql_plan(config,schema):
    output=io.StringIO();context=MigrationContext.configure(dialect_name='postgresql',opts={'as_sql':True,'output_buffer':output})
    operations=Operations(context)
    for operation in migration_operations(config,schema):operations.invoke(operation)
    return output.getvalue()


def apply_migration(connection,config,schema):
    context=MigrationContext.configure(connection,opts={'version_table_schema':schema})
    revision=context.get_current_revision()
    if revision=='silver_v1_initial':
        verify_schema(connection,config,schema)
        return
    if revision is not None:raise ValueError('Révision Silver inconnue')
    operations=Operations(context)
    for operation in migration_operations(config,schema):operations.invoke(operation)
    from alembic.script import ScriptDirectory,Script
    from types import SimpleNamespace
    directory=ScriptDirectory('.')
    directory.revision_map.add_revision(Script(SimpleNamespace(revision='silver_v1_initial',down_revision=None,branch_labels=None,depends_on=None),'silver_v1_initial','generated'))
    context.stamp(directory,'silver_v1_initial')


def verify_schema(connection,config,schema):
    expected=list(technical(schema).values())+[data_table(spec,sa.MetaData(),schema) for spec in config['tables']]
    inspector=sa.inspect(connection)
    for table in expected:
        actual=connection.execute(sa.text("SELECT a.attname, format_type(a.atttypid,a.atttypmod) AS declaration FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=:schema AND c.relname=:table AND a.attnum>0 AND NOT a.attisdropped ORDER BY a.attnum"),{'schema':schema,'table':table.name}).mappings().all()
        if [(column['attname'],canonical_type(column['declaration'])) for column in actual] != [(column.name,canonical_type(str(column.type.compile(dialect=connection.dialect)))) for column in table.c]:raise ValueError('Le schéma Silver diffère du contrat approuvé')
        if set(inspector.get_pk_constraint(table.name,schema=schema)['constrained_columns'])!=set(table.primary_key.columns.keys()):raise ValueError('Clé primaire Silver modifiée')
    for spec in config['tables']:
        actual=inspector.get_foreign_keys(spec['name'],schema=schema)
        expected={(tuple(item['columns']),item['references_table'],tuple(item['references_columns']),item['match'].upper()) for item in spec['foreign_keys']}
        found={(tuple(item['constrained_columns']),item['referred_table'],tuple(item['referred_columns']),item.get('options',{}).get('match','SIMPLE')) for item in actual if item['referred_schema']==schema and item.get('options',{}).get('deferrable')}
        if found!=expected:raise ValueError('Relations Silver modifiées depuis la revue')


def canonical_type(value):
    value=re.sub(r'\s+',' ',value.upper().strip())
    scalar=value.replace('[]','')
    aliases={'INT':'INTEGER','INT4':'INTEGER','INT8':'BIGINT','INT2':'SMALLINT','BOOL':'BOOLEAN','DECIMAL':'NUMERIC',
        'FLOAT8':'DOUBLE PRECISION','FLOAT4':'REAL','FLOAT':'DOUBLE PRECISION','BPCHAR':'CHAR','CHARACTER':'CHAR',
        'CHARACTER VARYING':'VARCHAR','TIMESTAMPTZ':'TIMESTAMP WITH TIME ZONE','TIMESTAMP':'TIMESTAMP WITHOUT TIME ZONE',
        'TIME':'TIME WITHOUT TIME ZONE','TIMETZ':'TIME WITH TIME ZONE','VARBIT':'BIT VARYING'}
    base=scalar.split('(')[0].strip()
    if base in aliases:value=aliases[base]+value[len(base):]
    if base=='FLOAT' and '(' in scalar:value=('REAL' if int(re.search(r'\d+',scalar)[0])<=24 else 'DOUBLE PRECISION')+('[]' if value.endswith('[]') else '')
    return re.sub(r'\s+','',value)


def native_rows(connection,table,rows,run_id):
    """PostgreSQL checks the actual native types in batches, falling back to individual diagnostics."""
    quote=connection.dialect.identifier_preparer.quote
    declarations=', '.join(f'{quote(column.name)} {column.type.compile(dialect=connection.dialect)}' for column in table.c)
    statement=sa.text(f'SELECT * FROM jsonb_to_recordset(CAST(:payload AS JSONB)) AS record ({declarations})')
    candidates=[]
    for row in rows:
        if row['state']!='retained':continue
        candidates.append((row,{**safe(row['data']),'_row_id':row['id'],'_run_id':str(run_id),'_quality':safe(row['quality'])}))
    native={}
    def accept(row,value):
        def finite(item):
            if isinstance(item,float):return math.isfinite(item)
            if isinstance(item,Decimal):return item.is_finite()
            if isinstance(item,dict):return all(finite(value) for value in item.values())
            if isinstance(item,(list,tuple)):return all(finite(value) for value in item)
            return True
        if not finite(dict(value)):
            row['state']='pending';row['errors'].append({'column':'','code':'non_finite','message':'Une valeur numérique non finie n’est pas une mesure interprétable'})
        else:native[row['id']]=dict(value)
    for start in range(0,len(candidates),500):
        chunk=candidates[start:start+500]
        try:
            with connection.begin_nested():
                values=connection.execute(statement,{'payload':json.dumps([item for _,item in chunk],allow_nan=False)}).mappings().all()
            for (row,_),value in zip(chunk,values):accept(row,value)
        except sa.exc.DBAPIError:
            for row,item in chunk:
                try:
                    with connection.begin_nested():value=connection.execute(statement,{'payload':json.dumps([item],allow_nan=False)}).mappings().one()
                    accept(row,value)
                except sa.exc.DBAPIError:
                    row['state']='pending';row['errors'].append({'column':'','code':'postgresql_type','message':'Le type natif PostgreSQL refuse les valeurs ; consulter le contrat'})
    return native


def counts(connection,config,schema):
    tech=technical(schema);result={}
    for spec in config['tables']:
        table=data_table(spec,sa.MetaData(),schema)
        states=dict(connection.execute(sa.select(tech['lineage'].c.state,sa.func.count()).where(tech['lineage'].c.table_name==spec['name']).group_by(tech['lineage'].c.state)).all())
        result[spec['name']]={'received':sum(states.values()),'retained':connection.scalar(sa.select(sa.func.count()).select_from(table)),
            'copies':states.get('copy',0),'pending':states.get('pending',0),'excluded':states.get('excluded',0),'reintegrated':states.get('reintegrated',0)}
        result[spec['name']]['reconciled']=result[spec['name']]['received']==sum(result[spec['name']][key] for key in ('retained','copies','pending','excluded'))
        by_batch={}
        batch=tech['lineage'].c.sources[0]['batch_id'].astext
        for batch_id,state,count in connection.execute(sa.select(batch,tech['lineage'].c.state,sa.func.count()).where(tech['lineage'].c.table_name==spec['name']).group_by(batch,tech['lineage'].c.state)):
            stats=by_batch.setdefault(batch_id,{'received':0,'retained':0,'copies':0,'pending':0,'excluded':0})
            stats['received']+=count;stats[{'copy':'copies','reintegrated':'retained'}.get(state,state)]+=count
        result[spec['name']]['by_primary_batch']=by_batch
    return result

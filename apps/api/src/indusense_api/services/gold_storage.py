"""Stockage Gold canonique, registres et DDL soumise à approbation."""
import io
from uuid import UUID
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from alembic.migration import MigrationContext
from alembic.operations import Operations,ops
from .silver_storage import NativeType
from indusense_ingestion.silver_engine import typed,safe

def tables(config,schema):
    m=sa.MetaData(schema=schema)
    data=sa.Table('dataset',m,*[sa.Column(spec['name'],NativeType(spec['sql_type'])) for spec in config['features']],
        sa.Column('_row_id',sa.Uuid(),primary_key=True),sa.Column('_entity',sa.Text(),nullable=False),sa.Column('_observed_at',sa.DateTime(timezone=True),nullable=False),
        sa.Column('_label',sa.Float()),sa.Column('_label_status',sa.Text(),nullable=False),sa.Column('_split',sa.Text()),sa.Column('_payload',JSONB(),nullable=False))
    result={'dataset':data}
    for name in ('labels','exclusions','partitions','lineage','ingestion_errors'):
        result[name]=sa.Table('_'+name,m,sa.Column('id',sa.Text(),primary_key=True),sa.Column('payload',JSONB(),nullable=False))
    result['receipt']=sa.Table('_receipt',m,sa.Column('seal',sa.String(64),primary_key=True),sa.Column('payload',JSONB(),nullable=False))
    return result

def tracking_tables():
    from .. import catalog as db
    result=[]
    for source in (db.gold_preparations,db.gold_executions):
        table=source.to_metadata(sa.MetaData(),schema='versionning')
        for constraint in list(table.foreign_key_constraints):
            table.constraints.remove(constraint)
            for element in constraint.elements:table.foreign_keys.discard(element)
        result.append(table)
    return result

def operations(config,schema):
    from sqlalchemy.dialects.postgresql import dialect
    result=[ops.ExecuteSQLOp('CREATE SCHEMA IF NOT EXISTS '+dialect().identifier_preparer.quote(schema))]
    for table in tracking_tables():
        operation=ops.CreateTableOp.from_table(table);operation.if_not_exists=True;result.append(operation)
    result.extend(ops.CreateTableOp.from_table(table) for table in tables(config,schema).values())
    return result

def sql(config,schema):
    output=io.StringIO();context=MigrationContext.configure(dialect_name='postgresql',opts={'as_sql':True,'output_buffer':output});executor=Operations(context)
    for operation in operations(config,schema):executor.invoke(operation)
    return output.getvalue()

def preflight(connection,config,result):
    """Vérifier les types natifs sans créer de table, puis figer leur représentation."""
    from .silver_storage import native_rows
    from indusense_ingestion.silver_contracts import digest
    table=sa.Table('_gold_preview',sa.MetaData(),*[sa.Column(spec['name'],NativeType(spec['sql_type'])) for spec in config['features']],sa.Column('_row_id',sa.Uuid()))
    candidates=[{'id':row['id'],'data':row['data'],'quality':row['quality'],'state':'retained','errors':[]} for row in result['rows']]
    native=native_rows(connection,table,candidates,UUID(int=0));invalid=[]
    for row in result['rows']:
        if row['id'] not in native:invalid.append(row['id']);continue
        try:
            values={spec['name']:safe(native[row['id']][spec['name']]) for spec in config['features']}
            for spec in config['features']:typed(values[spec['name']],{'type':spec['type'],'silver_type':spec['sql_type']})
            row['data']=values
        except (ValueError,TypeError):invalid.append(row['id'])
    result['hash']=digest(result['rows'])
    return invalid

def write(connection,config,schema,result,seal):
    from .silver_storage import canonical_type
    target=tables(config,schema);inspector=sa.inspect(connection)
    if inspector.has_table('_receipt',schema=schema):
        receipt=connection.scalar(sa.select(target['receipt'].c.seal))
        if receipt:
            if receipt!=seal:raise ValueError('Le Gold de cette version est déjà créé avec une autre recette')
            return
    else:ensure_schema(connection,config,schema)
    for row in result['rows']:
        values={spec['name']:typed(row['data'][spec['name']],{'type':spec['type'],'silver_type':spec['sql_type']}) for spec in config['features']}
        from datetime import datetime
        values.update(_row_id=UUID(row['id']),_entity=row['entity'],_observed_at=datetime.fromisoformat(row['at']),_label=row['label'],_label_status=row['label_status'],_split=row['split'],_payload=row)
        connection.execute(target['dataset'].insert().values(**values))
        for name,payload in (('labels',{key:row[key] for key in ('id','label','label_status','label_available_at','events','reason')}),('lineage',row['lineage'])):
            connection.execute(target[name].insert().values(id=row['id'],payload=safe(payload)))
        if row['split']:connection.execute(target['partitions'].insert().values(id=row['id'],payload={'partition':row['split']}))
    for index,item in enumerate(result['exclusions']):connection.execute(target['exclusions'].insert().values(id=str(index),payload=safe(item)))
    from indusense_ingestion.silver_contracts import digest
    connection.execute(target['receipt'].insert().values(seal=seal,payload={'hash':result['hash'],'metrics':result['metrics'],'exclusions_hash':digest(result['exclusions'])}))

def ensure_schema(connection,config,schema):
    if sa.inspect(connection).has_table('_receipt',schema=schema):
        verify_schema(connection,config,schema);return
    executor=Operations(MigrationContext.configure(connection))
    for operation in operations(config,schema):executor.invoke(operation)

def verify_schema(connection,config,schema):
    from .silver_storage import canonical_type
    inspector=sa.inspect(connection)
    for table in tables(config,schema).values():
        actual=connection.execute(sa.text('SELECT a.attname,format_type(a.atttypid,a.atttypmod) AS declaration FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=:schema AND c.relname=:table AND a.attnum>0 AND NOT a.attisdropped ORDER BY a.attnum'),{'schema':schema,'table':table.name}).mappings().all()
        if [(item['attname'],canonical_type(item['declaration'])) for item in actual]!=[(column.name,canonical_type(str(column.type.compile(dialect=connection.dialect)))) for column in table.c]:raise ValueError('Le schéma Gold diffère de la migration approuvée ; nouvelle version requise')
        if set(inspector.get_pk_constraint(table.name,schema=schema)['constrained_columns'])!=set(table.primary_key.columns.keys()):raise ValueError('Clé primaire Gold modifiée')

def verify(connection,config,schema):
    from indusense_ingestion.silver_contracts import digest
    verify_schema(connection,config,schema)
    target=tables(config,schema);rows=[]
    for native in connection.execute(sa.select(target['dataset']).order_by(target['dataset'].c._entity,target['dataset'].c._observed_at)).mappings():
        row=native['_payload']
        if any(safe(native[spec['name']])!=row['data'][spec['name']] for spec in config['features']):raise ValueError('Donnée Gold modifiée après ingestion')
        if (str(native['_row_id']),native['_entity'],native['_observed_at'].isoformat(),native['_label'],native['_label_status'],native['_split'])!=(row['id'],row['entity'],row['at'],row['label'],row['label_status'],row['split']):raise ValueError('Métadonnées Gold modifiées après ingestion')
        rows.append(row)
    rows.sort(key=lambda row:(row['entity'],row['at']))
    expected=connection.execute(sa.select(target['receipt'])).mappings().one()
    if digest(rows)!=expected['payload']['hash']:raise ValueError('Le contenu Gold ne correspond plus au sceau')
    labels={row['id']:row['payload'] for row in connection.execute(sa.select(target['labels'])).mappings()}
    lineage={row['id']:row['payload'] for row in connection.execute(sa.select(target['lineage'])).mappings()}
    partitions={row['id']:row['payload'] for row in connection.execute(sa.select(target['partitions'])).mappings()}
    for row in rows:
        if labels.get(row['id'])!={key:row[key] for key in ('id','label','label_status','label_available_at','events','reason')} or lineage.get(row['id'])!=row['lineage']:raise ValueError('Registre Gold modifié après ingestion')
    if partitions!={row['id']:{'partition':row['split']} for row in rows if row['split']}:raise ValueError('Manifeste des partitions modifié')
    exclusions=[row['payload'] for row in connection.execute(sa.select(target['exclusions']).order_by(sa.cast(target['exclusions'].c.id,sa.Integer))).mappings()]
    if digest(exclusions)!=expected['payload']['exclusions_hash']:raise ValueError('Registre des exclusions modifié')
    return rows,expected['seal']

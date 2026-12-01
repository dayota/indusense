"""Fiche dataset lisible, avec les limites et preuves du Gold réellement publié."""
import json

def markdown(config,result,manifest,publication):
    def block(value):return '\n```json\n'+json.dumps(value,ensure_ascii=False,indent=2)+'\n```\n'
    def cell(value):return str(value).replace('|','\\|').replace('\n',' ')
    target=config['target'];metrics=result['metrics']
    lines=['# Fiche dataset Gold','\n## 1. Question métier',config['purpose'],
        '\n## 2. Définition de la cible',target['justification'],block(target),
        '\n## 3. Population et grain',config['observations']['justification'],block(config['observations']),
        '\n## 4. Volumes et qualité des labels',block(metrics),
        '\n## 5. Variables et provenance','\n| Variable | Type SQL | Calcul | Fenêtre passée (s) | Retard (s) | Justification |','| --- | --- | --- | ---: | ---: | --- |']
    for feature in config['features']:lines.append('| '+' | '.join(cell(feature[key]) for key in ('name','sql_type','method','window_seconds','lag_seconds','justification'))+' |')
    lines.extend(['\n## 6. Transformations subies',
        'Les conversions, corrections et déduplications sont documentées dans les registres Silver. Les variables Gold sont reconstruites à partir de ce Silver scellé.',
        block({'silver_seal':manifest['silver_seal'],'recipe':config['version'],'code_hash':manifest.get('code_hash'),'content_hash':manifest['content_hash']}),
        '\n## 7. Limites connues',
        f"Labels inconnus : {metrics['labels'].get('unknown',0)}. Observations censurées : {metrics['labels'].get('censored',0)}. Ces observations restent dans le Gold et ne sont pas forcées en négatifs.",
        block([{'feature':feature['name'],'assumption':feature['availability_justification']} for feature in config['features'] if feature['availability']=='event-time-assumption']),
        '\n## 8. Découpage',config['partitions']['justification'],block(config['partitions']),
        'Les identifiants exacts sont conservés dans partitions.json ; les observations purgées ou exclues sont conservées dans exclusions.json.',
        '\n## 9. Préparation de l’entraînement',
        'Les métriques du modèle et le point de fonctionnement seront définis au palier Entraînement. Aucun score de modèle n’est fabriqué par l’ingestion.',block(result['preprocessing']),
        '\n## 10. Décisions et reproductibilité',
        'Les rapprochements nécessitant une revue ont été confirmés ou exclus avec justification. Les choix de prétraitement ne sont pas ajustés dans le Gold canonique.',block(publication)])
    return '\n'.join(lines)+'\n'

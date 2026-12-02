"""Questionnaire Markdown réimportable ; seules les zones de réponse changent."""
import base64
import json
import re

MANIFEST=re.compile(r'^<!-- indusense-questions:([A-Za-z0-9+/=]+) -->$',re.M)
ANSWERS=re.compile(r'^<!-- indusense-answer:([a-f0-9]{64}) -->\n(.*?)\n<!-- /indusense-answer:\1 -->$',re.M|re.S)


def export(document):
    manifest=base64.b64encode(json.dumps(document,ensure_ascii=False).encode()).decode('ascii')
    lines=['# InduSense — Questions à l’équipe métier','',
        f"Version du modèle : `{document['model_version_id']}`",f"Analyse : `{document['analysis_id']}`",'',
        'Complétez uniquement les zones de réponse entre les commentaires `indusense-answer`. Conservez les identifiants et les commentaires pour le réimport.',
        'Les justifications des questions supprimées sont conservées en lecture seule.','',f'<!-- indusense-questions:{manifest} -->','']
    for index,question in enumerate(document['questions'],1):
        label='Justification de suppression (lecture seule)' if question.get('dismissed') else 'Réponse de l’équipe métier'
        observations=f" · **Observations :** {question['count']}" if question['count'] is not None else ''
        lines.extend([f"## {index}. {question['table']} / {question['column']}",'',
            f"**Motif :** {question['reason']}{observations}",'',question['question'],'',f'### {label}','',
            f"<!-- indusense-answer:{question['id']} -->",question['answer'],f"<!-- /indusense-answer:{question['id']} -->",''])
    return '\n'.join(lines)+'\n'


def read(content):
    text=content.decode('utf-8-sig').replace('\r\n','\n')
    manifests=list(MANIFEST.finditer(text))
    if len(manifests)!=1:raise ValueError('Métadonnées Markdown absentes ou dupliquées ; utilisez le questionnaire téléchargé')
    document=json.loads(base64.b64decode(manifests[0][1],validate=True))
    if not isinstance(document,dict) or not isinstance(document.get('questions'),list):raise ValueError('Métadonnées Markdown invalides')
    entries=list(ANSWERS.finditer(text));expected={question['id'] for question in document['questions']}
    if len(entries)!=len(expected) or {entry[1] for entry in entries}!=expected:raise ValueError('Une zone de réponse est absente, dupliquée ou modifiée')
    def without_answers(value):return ANSWERS.sub(lambda match:'[Réponse '+match[1]+']',value).strip()
    if without_answers(text)!=without_answers(export(document)):raise ValueError('Seules les zones de réponse du questionnaire Markdown peuvent être modifiées')
    responses={entry[1]:entry[2] for entry in entries}
    for question in document['questions']:question['answer']=responses[question['id']]
    return document

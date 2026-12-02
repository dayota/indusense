"""Document de discussion métier, sans inclusion des données sources."""
from io import BytesIO
import base64
import json
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,KeepTogether,Flowable
from pypdf import PdfReader,PdfWriter
from pypdf.errors import PyPdfError

MANIFEST_FIELD='_indusense_manifest'


class AnswerField(Flowable):
    def __init__(self,question,width):
        super().__init__();self.question=question;self.width=width;self.height=140

    def draw(self):
        self.canv.acroForm.textfield(name='answer_'+self.question['id'],tooltip='Réponse de l’équipe métier',
            x=0,y=0,width=self.width,height=self.height,relative=True,value='',fontName='Helvetica',fontSize=10,
            fieldFlags='multiline readOnly' if self.question.get('dismissed') else 'multiline',annotationFlags='print',maxlen=20000,borderColor=colors.grey,fillColor=colors.whitesmoke)


def export(document):
    buffer=BytesIO();styles=getSampleStyleSheet();story=[]
    def paragraph(value,style='BodyText'):
        return Paragraph(escape(str(value)).replace('\n','<br/>'),styles[style])
    story.extend([paragraph('InduSense — Questions à l’équipe métier','Title'),
        paragraph('Version du modèle : '+document['model_version_id']),paragraph('Analyse : '+document['analysis_id']),
        paragraph('Complétez les champs de réponse, enregistrez le PDF puis importez-le dans InduSense. Conservez les champs du formulaire : ne pas imprimer vers un nouveau PDF.'),
        paragraph('Les réponses documentent les décisions métier. Les données Bronze restent inchangées.'),Spacer(1,18)])
    for index,question in enumerate(document['questions'],1):
        observations=f" — {question['count']} observations" if question['count'] is not None else ''
        story.append(KeepTogether([paragraph(f"{index}. {question['table']} / {question['column']}",'Heading2'),
            paragraph(f"{question['reason']}{observations}"),paragraph(question['question'])]))
        label='Question supprimée — justification' if question.get('dismissed') else 'Réponse de l’équipe métier'
        story.extend([KeepTogether([paragraph(label,'Heading3'),AnswerField(question,A4[0]-72)]),Spacer(1,20)])
    if not document['questions']:story.append(paragraph('Aucune question proposée par cette analyse.'))
    def footer(canvas,doc):
        if doc.page==1:
            manifest=base64.b64encode(json.dumps(document,ensure_ascii=False).encode()).decode('ascii')
            canvas.acroForm.textfield(name=MANIFEST_FIELD,value=manifest,x=0,y=0,width=1,height=1,fontSize=1,
                maxlen=len(manifest),fieldFlags='readOnly',annotationFlags='hidden')
        canvas.saveState();canvas.setFont('Helvetica',8);canvas.setFillColor(colors.grey)
        canvas.drawRightString(A4[0]-36,24,f'InduSense · {doc.page}');canvas.restoreState()
    SimpleDocTemplate(buffer,pagesize=A4,rightMargin=36,leftMargin=36,topMargin=36,bottomMargin=42,title='Questions à l’équipe métier',author='InduSense').build(story,onFirstPage=footer,onLaterPages=footer)
    # pypdf preserves Unicode answers in /V, including characters outside Latin-1.
    writer=PdfWriter(clone_from=PdfReader(BytesIO(buffer.getvalue())))
    values={'answer_'+question['id']:question['answer'] for question in document['questions']}
    if values:
        for page in writer.pages:
            if page.get('/Annots'):writer.update_page_form_field_values(page,values,auto_regenerate=False)
    output=BytesIO();writer.write(output)
    return output.getvalue()


def read(content):
    try:
        reader=PdfReader(BytesIO(content))
        if reader.is_encrypted:raise ValueError('Les PDF chiffrés ne sont pas acceptés')
        fields=reader.get_form_text_fields() or {}
        manifest=fields.get(MANIFEST_FIELD)
        if not isinstance(manifest,str) or len(manifest)>2*1024*1024:raise ValueError('Métadonnées InduSense absentes ou invalides ; utilisez le PDF téléchargé sans aplatir le formulaire')
        document=json.loads(base64.b64decode(manifest,validate=True))
        if not isinstance(document,dict) or not isinstance(document.get('questions'),list):raise ValueError('Métadonnées de questions invalides')
        expected={MANIFEST_FIELD}|{'answer_'+question['id'] for question in document['questions']}
        if set(fields)!=expected:raise ValueError('Des champs du formulaire ont été supprimés ou modifiés')
        for question in document['questions']:
            value=fields['answer_'+question['id']]
            if value is None:value=''
            if not isinstance(value,str) or len(value)>20000:raise ValueError('Réponse PDF invalide ou trop longue')
            question['answer']=value
        return document
    except (PyPdfError,KeyError,TypeError,UnicodeError,ValueError) as error:
        raise ValueError('Import PDF refusé : '+str(error)) from None

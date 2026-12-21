"""Textos fijos del flujo. Dependen del idioma detectado en cada mensaje, no del idioma de la interfaz."""
import re

from django.conf import settings

from corpus import articles
from corpus.models import Document

Kind = Document.Kind

_NAME = settings.ASSISTANT_NAME

RESPONSES = {
    "greeting": {
        "es": f"¡Hola! Soy **{_NAME}**, tu asistente para explorar dilemas éticos en inteligencia artificial, comunicación y periodismo. ¿Qué te gustaría hacer hoy: consultar un concepto, explorar casos o analizar un dilema?",
        "en": f"Hi! I'm **{_NAME}**, your assistant for exploring ethical dilemmas in artificial intelligence, communication and journalism. What would you like to do today: look up a concept, explore cases or analyze a dilemma?",
        "pt": f"Olá! Sou **{_NAME}**, seu assistente para explorar dilemas éticos em inteligência artificial, comunicação e jornalismo. O que você gostaria de fazer hoje: consultar um conceito, explorar casos ou analisar um dilema?",
    },
    "about": {
        "es": f"Soy **{_NAME}**, un asistente de consulta sobre ética en inteligencia artificial, comunicación y periodismo. Puedo **explicar conceptos**, **presentar casos** y **analizar dilemas éticos**. Respondo únicamente con los documentos PDF del corpus del proyecto, indico la fuente de cada afirmación y te aviso cuando no tengo evidencia suficiente. Soy un sistema automatizado: puedo equivocarme y no sustituyo la asesoría jurídica o profesional.",
        "en": f"I'm **{_NAME}**, a reference assistant on ethics in artificial intelligence, communication and journalism. I can **explain concepts**, **present cases** and **analyze ethical dilemmas**. I answer only from the project's PDF corpus, cite the source of each statement and tell you when I lack enough evidence. I am an automated system: I can be wrong and I do not replace legal or professional advice.",
        "pt": f"Sou **{_NAME}**, um assistente de consulta sobre ética em inteligência artificial, comunicação e jornalismo. Posso **explicar conceitos**, **apresentar casos** e **analisar dilemas éticos**. Respondo apenas com os documentos PDF do corpus do projeto, indico a fonte de cada afirmação e aviso quando não tenho evidências suficientes. Sou um sistema automatizado: posso errar e não substituo a assessoria jurídica ou profissional.",
    },
    "farewell": {
        "es": f"¡Gracias por conversar con {_NAME}! Recuerda que una decisión responsable comienza con una reflexión informada. ¡Hasta pronto!",
        "en": f"Thank you for talking with {_NAME}! Remember that a responsible decision begins with informed reflection. See you soon!",
        "pt": f"Obrigado por conversar com {_NAME}! Lembre-se de que uma decisão responsável começa com uma reflexão informada. Até breve!",
    },
    "ambiguous": {
        "es": "Necesito un poco más de información para ayudarte. ¿Puedes indicarme el tema, la situación concreta o el principio ético que te interesa?",
        "en": "I need a bit more information to help you. Could you tell me the topic, the specific situation or the ethical principle you are interested in?",
        "pt": "Preciso de um pouco mais de informação para ajudar. Você pode indicar o tema, a situação concreta ou o princípio ético que lhe interessa?",
    },
    "which_document": {
        "es": "En el corpus hay más de un documento con ese nombre: {documents}. ¿De cuál de ellos quieres saber?",
        "en": "The corpus has more than one document by that name: {documents}. Which one do you want to know about?",
        "pt": "O corpus tem mais de um documento com esse nome: {documents}. Sobre qual deles você quer saber?",
    },
    "out_of_domain": {
        "es": "Esa consulta está fuera de mi ámbito. Solo respondo sobre ética, inteligencia artificial, comunicación y periodismo. ¿Quieres plantear una pregunta sobre alguno de estos temas?",
        "en": "That question is outside my scope. I only answer about ethics, artificial intelligence, communication and journalism. Would you like to ask about one of these topics?",
        "pt": "Essa pergunta está fora do meu âmbito. Só respondo sobre ética, inteligência artificial, comunicação e jornalismo. Quer fazer uma pergunta sobre algum desses temas?",
    },
    "no_evidence": {
        "es": "No tengo información suficiente en los documentos del corpus para responder con fundamento, y prefiero no inventar una respuesta. Prueba a reformular tu consulta o a preguntar por otro aspecto del tema.",
        "en": "I don't have enough information in the corpus documents to give a grounded answer, and I'd rather not make one up. Try rephrasing your question or asking about another aspect of the topic.",
        "pt": "Não tenho informações suficientes nos documentos do corpus para responder com fundamento e prefiro não inventar uma resposta. Tente reformular a pergunta ou perguntar sobre outro aspecto do tema.",
    },
    # La pregunta pide algo que con certeza no está en el corpus: se dice exactamente qué falta.
    "missing_article": {
        "es": "No hay un artículo {article} en «{document}» dentro del corpus, así que no puedo citarlo ni decir qué establece sin inventarlo. ¿Quieres consultar otro artículo o el tema que te interesa?",
        "en": "There is no article {article} in “{document}” in the corpus, so I can't quote it or say what it establishes without making it up. Would you like to ask about another article or the topic you're interested in?",
        "pt": "Não há um artigo {article} em «{document}» no corpus, então não posso citá-lo nem dizer o que estabelece sem inventar. Quer consultar outro artigo ou o tema que lhe interessa?",
    },
    "missing_law": {
        "es": "La {law} no está entre los documentos del corpus, así que no puedo decir qué establece sin inventarlo. En la Biblioteca puedes ver las normas y documentos que sí incluye.",
        "en": "{law} is not among the corpus documents, so I can't say what it establishes without making it up. The Library lists the laws and documents it does include.",
        "pt": "A {law} não está entre os documentos do corpus, então não posso dizer o que estabelece sem inventar. Na Biblioteca você pode ver as normas e documentos que ele inclui.",
    },
    "error": {
        "es": "Ocurrió un problema al procesar tu consulta. Por favor, inténtalo nuevamente.",
        "en": "Something went wrong while processing your question. Please try again.",
        "pt": "Ocorreu um problema ao processar sua consulta. Por favor, tente novamente.",
    },
}

# Sugerencias de seguimiento. Salen de las fuentes que citó cada respuesta, así llevan a lo que el corpus sí contiene:
# profundizar en el artículo o documento citado, contrastarlo con otro y pasar al modo siguiente.
_NEXT_MODE = {
    "A": {"es": ("Buscar casos sobre este concepto", "B"), "en": ("Find cases about this concept", "B"), "pt": ("Buscar casos sobre este conceito", "B")},
    "B": {"es": ("Analizar este caso como dilema ético", "C"), "en": ("Analyze this case as an ethical dilemma", "C"), "pt": ("Analisar este caso como dilema ético", "C")},
    "C": {"es": ("Buscar casos similares", "B"), "en": ("Find similar cases", "B"), "pt": ("Buscar casos semelhantes", "B")},
}
_DEEPEN_ARTICLE = {
    "es": ("Más sobre el art. {n} de {short}", "¿Qué más establece el artículo {n} de «{title}»?"),
    "en": ("More on art. {n} of {short}", "What else does article {n} of «{title}» establish?"),
    "pt": ("Mais sobre o art. {n} de {short}", "O que mais estabelece o artigo {n} de «{title}»?"),
}
_DEEPEN_DOCUMENT = {
    "es": ("Profundizar en {short}", "¿Qué más dice «{title}» sobre este tema?"),
    "en": ("Go deeper into {short}", "What else does «{title}» say about this topic?"),
    "pt": ("Aprofundar em {short}", "O que mais diz «{title}» sobre este tema?"),
}
_COMPARE_TWO = {
    "es": ("Comparar {a} y {b}", "Compara lo que dicen «{ta}» y «{tb}» sobre este tema"),
    "en": ("Compare {a} and {b}", "Compare what «{ta}» and «{tb}» say about this topic"),
    "pt": ("Comparar {a} e {b}", "Compare o que dizem «{ta}» e «{tb}» sobre este tema"),
}
COMPARE_MAX = 40
_COMPARE_BOTH = {"es": "Comparar ambos documentos", "en": "Compare both documents", "pt": "Comparar os dois documentos"}
# Pregunta demasiado vaga: en lugar de solo pedir más datos, se ofrecen las lecturas posibles, una por modo.
_CLARIFY = {
    "es": (("Explicar un principio ético", "¿Qué es la transparencia en el periodismo y por qué importa?", "A"),
           ("Ver casos reales", "¿Qué casos reales hay sobre el uso de IA en las redacciones?", "B"),
           ("Analizar un dilema", "¿Debe un medio avisar siempre que un texto se escribió con IA?", "C")),
    "en": (("Explain an ethical principle", "What is transparency in journalism and why does it matter?", "A"),
           ("See real cases", "What real cases are there about the use of AI in newsrooms?", "B"),
           ("Analyze a dilemma", "Should a news outlet always disclose that a text was written with AI?", "C")),
    "pt": (("Explicar um princípio ético", "O que é a transparência no jornalismo e por que importa?", "A"),
           ("Ver casos reais", "Que casos reais existem sobre o uso de IA nas redações?", "B"),
           ("Analisar um dilema", "Um veículo deve sempre avisar que um texto foi escrito com IA?", "C")),
}


def clarify(language: str) -> list[dict]:
    """Las interpretaciones posibles de una pregunta ambigua, como botones (criterio de gestión de la ambigüedad)."""
    return [{"label": label, "prompt": prompt, "mode": mode} for label, prompt, mode in _CLARIFY[language]]


def document_options(question: str, documents, mode: str) -> list[dict]:
    """«La Constitución» con dos en el corpus: un botón por documento, que repite la pregunta diciendo de qué país."""
    items = []
    for document in documents:
        where = document.country or document.title
        label = f"{short_title(document.title)} ({document.country})" if document.country else short_title(document.title)
        items.append({"label": label, "prompt": f"{question.strip()} ({where})", "mode": mode})
    return items


_COMPARE_OTHERS = {
    "es": ("¿Qué dicen otros documentos?", "¿Qué dicen otros documentos del corpus sobre este tema?"),
    "en": ("What do other documents say?", "What do other documents in the corpus say about this topic?"),
    "pt": ("O que dizem outros documentos?", "O que dizem outros documentos do corpus sobre este tema?"),
}
# «¿Qué dice la ley sobre…?» sin decir cuál: se responde con la norma del corpus que trata el tema y se dice cuál se
# asumió, para que el usuario pueda corregir la interpretación (criterio de gestión de la ambigüedad).
ASSUMED_LAW = {
    "es": "Entiendo que preguntas por {documents}, que es donde el corpus trata el tema. Si te refieres a otra norma, dímelo.",
    "en": "I take it you mean {documents}, which is where the corpus covers this topic. If you mean another law, tell me.",
    "pt": "Entendo que você pergunta sobre {documents}, que é onde o corpus trata o tema. Se você se refere a outra norma, me diga.",
}
# Si además hay otras normas entre las fuentes, se ofrecen como lecturas posibles antes de responder.
LAW_READINGS = {
    "es": "«La ley» puede referirse a más de una norma del corpus. Respondo según {documents}, que es donde se trata el "
          "tema; también podría tratarse de {others}. ¿Te refieres a alguna de ellas?",
    "en": "\"The law\" could mean more than one law in the corpus. I'm answering from {documents}, which is where the topic "
          "is covered; it could also be {others}. Do you mean one of those?",
    "pt": "«A lei» pode se referir a mais de uma norma do corpus. Respondo segundo {documents}, que é onde o tema é "
          "tratado; também poderia ser {others}. Você se refere a alguma delas?",
}
AND = {"es": " y ", "en": " and ", "pt": " e "}
OR = {"es": " o ", "en": " or ", "pt": " ou "}
# «El otro manual que mencionaste»: se dice qué documentos citados antes se tomaron, por si el usuario pensaba en otro.
REFERENCED = {
    "es": "Tomo los documentos que cité antes: {documents}.",
    "en": "I'm using the documents I cited before: {documents}.",
    "pt": "Uso os documentos que citei antes: {documents}.",
}
# Marco de referencia de los dilemas: se arma con los metadatos de los documentos citados, no lo redacta el modelo.
FRAMEWORK_HEADING = {"es": "Marco de referencia", "en": "Reference framework", "pt": "Marco de referência"}
DOCUMENT_KIND = {  # por la etiqueta legible, que es lo que lleva cada resultado de la búsqueda
    Kind.CONSTITUTION.label: {"es": "constitución", "en": "constitution", "pt": "constituição"},
    Kind.LAW.label: {"es": "ley", "en": "law", "pt": "lei"},
    Kind.REGULATION.label: {"es": "norma administrativa", "en": "administrative regulation", "pt": "norma administrativa"},
    Kind.POLICY.label: {"es": "política editorial", "en": "editorial policy", "pt": "política editorial"},
    Kind.GUIDE.label: {"es": "guía", "en": "guide", "pt": "guia"},
    Kind.REPORT.label: {"es": "informe", "en": "report", "pt": "relatório"},
    Kind.COMPILATION.label: {"es": "compilación normativa", "en": "compilation of rules", "pt": "compilação normativa"},
}

_END = {"es": "Terminar conversación", "en": "End conversation", "pt": "Encerrar conversa"}
_BYE = {"es": "Adiós", "en": "Goodbye", "pt": "Tchau"}


def short_title(title: str) -> str:
    """«Ley 25.326 de Protección de los Datos Personales» → «Ley 25.326»: cabe en un botón."""
    match = re.match(r"(Ley \d+\.\d+|Constituci[oó]n|Disposici[oó]n \S+|Resoluci[oó]n \S+|Estatuto del Periodista)", title)
    if match:
        return match.group(1).rstrip(":")
    title = title.split(":")[0]
    if len(title) <= 36:
        return title
    return f"{title[:35].rsplit(' ', 1)[0]}…"  # sin cortar una palabra


def suggestions(mode: str, language: str, citations=()) -> list[dict]:
    """Caminos de seguimiento para una respuesta, a partir de sus fuentes citadas (dicts con title y section)."""
    items = []
    titles = list(dict.fromkeys(c["title"] for c in citations if c.get("title")))
    if titles:
        first = next(c for c in citations if c.get("title") == titles[0])
        numbers = sorted(articles.section_numbers(first.get("section") or ""))
        label, prompt = (_DEEPEN_ARTICLE if numbers else _DEEPEN_DOCUMENT)[language]
        values = {"n": numbers[0] if numbers else "", "short": short_title(titles[0]), "title": titles[0]}
        items.append({"label": label.format(**values), "prompt": prompt.format(**values), "mode": "A"})
        label, prompt = (_COMPARE_TWO if len(titles) >= 2 else _COMPARE_OTHERS)[language]
        values = {"a": short_title(titles[0]), "b": short_title(titles[-1]), "ta": titles[0], "tb": titles[-1]}
        label = label.format(**values)
        if len(label) > COMPARE_MAX:  # dos títulos largos no caben en un botón: el título completo va en la pregunta
            label = _COMPARE_BOTH[language]
        items.append({"label": label, "prompt": prompt.format(**values), "mode": mode})
    label, next_mode = _NEXT_MODE[mode][language]
    items.append({"label": label, "prompt": label, "mode": next_mode})
    items.append({"label": _END[language], "prompt": _BYE[language], "mode": mode, "end": True})
    return items

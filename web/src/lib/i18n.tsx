import { createContext, useContext, useMemo, useState, type ReactNode } from "react";

const en = {
  "nav.dashboard": "Dashboard", "nav.documents": "My Documents", "nav.assistant": "AI Assistant", "nav.activity": "Activity", "nav.settings": "Settings",
  "common.cancel": "Cancel", "common.delete": "Delete", "common.close": "Close", "common.retry": "Try again", "common.copy": "Copy", "common.copied": "Copied",
  "common.open": "Open", "common.loading": "Loading…", "common.viewAll": "View all", "common.loadMore": "Show more", "common.saved": "Saved",
  "err.load": "We couldn't load this. Please try again.",
  "login.title": "Welcome to RoboMind", "login.subtitle": "Enter your access code to continue.", "login.code": "Access code", "login.submit": "Continue", "login.wrong": "That access code isn't correct.",
  "dash.greeting.morning": "Good morning", "dash.greeting.afternoon": "Good afternoon", "dash.greeting.evening": "Good evening",
  "dash.subtitle": "Ask questions about your technical documents and get answers you can trace back to the source.",
  "dash.stat.documents": "Documents ready", "dash.stat.library": "Library size", "dash.stat.questions": "Questions asked", "dash.stat.conversations": "Conversations",
  "dash.quick.title": "Quick actions", "dash.quick.upload": "Add documents", "dash.quick.upload.desc": "Upload PDF, Word or text files",
  "dash.quick.ask": "Ask a question", "dash.quick.ask.desc": "Start a new conversation", "dash.quick.resume": "Continue last conversation", "dash.quick.resume.desc": "Pick up where you left off",
  "dash.recent.title": "Recent activity", "dash.recent.empty": "Nothing here yet. Your uploads and questions will appear here.",
  "dash.onboard.title": "Get started in three steps",
  "dash.onboard.1": "Upload your documents", "dash.onboard.1.desc": "Manuals, datasheets, procedures — PDF, Word or text.",
  "dash.onboard.2": "Ask in plain language", "dash.onboard.2.desc": "In English or French, just like asking a colleague.",
  "dash.onboard.3": "Check the sources", "dash.onboard.3.desc": "Every answer points to the document and page it came from.",
  "dash.processing_one": "1 document is being prepared…", "dash.processing_other": "{count} documents are being prepared…",
  "banner.basic.title": "Basic answer mode", "banner.basic.body": "The AI writing service isn't connected, so answers quote the most relevant passages from your documents directly. Ask your administrator to connect it for fully written answers.",
  "docs.title": "My Documents", "docs.subtitle": "Everything the assistant can read. Files stay private to your workspace.",
  "docs.drop.title": "Drop files here, or browse", "docs.drop.active": "Release to upload", "docs.drop.hint": "PDF, DOCX or TXT · up to {mb} MB each", "docs.browse": "Choose files",
  "docs.search": "Search documents", "docs.filter.all": "All", "docs.filter.ready": "Ready", "docs.filter.processing": "Processing", "docs.filter.failed": "Failed",
  "docs.empty.title": "No documents yet", "docs.empty.desc": "Upload your first document to start asking questions about it.",
  "docs.noresults": "No document matches “{query}”.",
  "docs.status.ready": "Ready", "docs.status.processing": "Processing", "docs.status.failed": "Failed",
  "docs.action.ask": "Ask", "docs.action.open": "View file", "docs.action.delete": "Delete",
  "docs.pages_one": "1 page", "docs.pages_other": "{count} pages",
  "docs.delete.title": "Delete this document?", "docs.delete.body": "“{name}” will be removed from your library and the assistant will no longer use it. This can't be undone.",
  "docs.deleted": "Document deleted.", "docs.added_one": "Document added. It's being prepared…", "docs.added_other": "{count} documents added. They're being prepared…",
  "docs.ready": "“{name}” is ready.", "docs.ready_many": "{count} documents are ready.", "docs.upload.type": "“{name}” isn't supported. Please upload PDF, DOCX or TXT files.", "docs.upload.size": "“{name}” is larger than {mb} MB.", "docs.upload.empty": "“{name}” is empty.",
  "docs.uploading": "Uploading", "docs.upload.error": "Upload failed",
  "chat.new": "New chat", "chat.history": "Conversations", "chat.nohistory": "Your conversations will appear here.",
  "chat.empty.title": "What would you like to know?", "chat.empty.desc": "Ask about anything in your documents, in English or French. I'll answer from them and show where each answer comes from.",
  "chat.tip.1": "Be specific: include model names, error codes or part numbers.", "chat.tip.2": "Ask follow-ups — I remember the conversation.", "chat.tip.3": "Use “Search in” to focus on a single document.",
  "chat.placeholder": "Ask a question…", "chat.send": "Send", "chat.stop": "Stop",
  "chat.scope.all": "All documents", "chat.scope.some_one": "1 document", "chat.scope.some_other": "{count} documents", "chat.scope.label": "Search in",
  "chat.scope.title": "Search in", "chat.scope.desc": "Choose which documents the assistant should use for this conversation.", "chat.scope.apply": "Apply", "chat.scope.everything": "All documents (recommended)",
  "chat.nodocs.title": "Add a document first", "chat.nodocs.desc": "The assistant answers from your documents. Upload at least one to begin.", "chat.nodocs.cta": "Go to My Documents", "chat.nodocs.banner": "No documents yet — I'll answer from general knowledge. Add documents to get answers based on them, with sources.", "chat.general": "General answer — not from your documents",
  "chat.waiting": "Your documents are still being prepared. You can ask once at least one is ready.",
  "chat.regenerate": "Try again", "chat.sources": "Sources", "chat.how": "How I got this answer", "chat.hideHow": "Hide details",
  "chat.quoted": "Quoted from your documents", "chat.stopped": "You stopped this answer.", "chat.opendoc": "Open document", "chat.page": "Page {n}", "chat.cited": "Used in the answer", "chat.alsofound": "Also considered",
  "chat.passage": "Passage from the document", "chat.delete.title": "Delete this conversation?", "chat.delete.body": "The conversation and its answers will be removed.", "chat.deleted": "Conversation deleted.", "chat.you": "You", "chat.assistant": "RoboMind",
  "chat.chars": "{n} / {max}", "chat.conversations": "Conversations", "chat.unverified_one": "1 statement couldn't be confirmed in your documents.", "chat.unverified_other": "{count} statements couldn't be confirmed in your documents.",
  "conf.high": "Well supported", "conf.medium": "Partly supported", "conf.low": "Low confidence — double-check", "conf.insufficient": "Not found in your documents",
  "match.strong": "Strong match", "match.good": "Good match", "match.weak": "Weak match",
  "step.understand.live": "Understanding your question", "step.understand.done": "Understood your question",
  "step.search.live": "Searching your documents", "step.search.done": "Searched your documents",
  "step.analyze.live": "Working through the details", "step.analyze.done": "Worked through the details",
  "step.write.live": "Writing the answer", "step.write.done": "Wrote the answer",
  "step.verify.live": "Checking the facts", "step.verify.done": "Checked the facts",
  "step.not_found.live": "Concluding", "step.not_found.done": "Found nothing relevant",
  "step.reply.live": "Replying", "step.reply.done": "Replied",
  "step.found_one": "Found 1 relevant passage", "step.found_other": "Found {count} relevant passages", "step.in_one": "in 1 document", "step.in_other": "in {count} documents",
  "step.none": "Nothing relevant in your documents", "step.verified": "{confirmed} of {checked} statements confirmed by your documents", "step.revised": "Rewritten after fact-checking",
  "activity.title": "Activity", "activity.subtitle": "What the assistant did, and how it reached each answer.",
  "activity.tab.timeline": "Timeline", "activity.tab.conversations": "Conversations",
  "activity.filter.all": "Everything", "activity.filter.question": "Questions", "activity.filter.document": "Documents",
  "activity.empty.title": "No activity yet", "activity.empty.desc": "Upload a document or ask a question — it will show up here.",
  "activity.event.question": "Asked a question", "activity.event.document_added": "Document added", "activity.event.document_failed": "Couldn't process a document", "activity.event.document_removed": "Document removed",
  "activity.how": "See how it was answered", "activity.hide": "Hide", "activity.open": "Open conversation", "activity.used": "Used: {docs}", "activity.took": "Took {seconds}s",
  "activity.conv.empty.title": "No conversations yet", "activity.conv.empty.desc": "Start one from the AI Assistant.", "activity.messages_one": "1 message", "activity.messages_other": "{count} messages",
  "time.today": "Today", "time.yesterday": "Yesterday",
  "settings.title": "Settings", "settings.subtitle": "Make RoboMind work the way you prefer.",
  "settings.profile": "Profile", "settings.name": "Your name", "settings.name.ph": "Optional", "settings.name.hint": "Used to greet you on the dashboard.",
  "settings.appearance": "Appearance", "settings.theme": "Theme", "theme.light": "Light", "theme.dark": "Dark", "theme.system": "System", "settings.language": "Interface language", "lang.auto": "Automatic", "lang.en": "English", "lang.fr": "Français",
  "settings.assistant": "Assistant", "settings.answerlang": "Answer language", "settings.answerlang.hint": "“Automatic” replies in the language of your question.",
  "settings.detail": "Answer length", "detail.concise": "Short", "detail.balanced": "Balanced", "detail.detailed": "Detailed", "settings.sources": "Sources per answer", "settings.sources.hint": "How many passages the assistant reads before answering.",
  "settings.data": "Your data", "settings.clearchats": "Delete all conversations", "settings.clearchats.desc": "Removes your chat history. Documents are kept.",
  "settings.cleardocs": "Delete all documents", "settings.cleardocs.desc": "Removes every document from your library.", "settings.confirm.type": "Type {word} to confirm",
  "settings.confirm.word": "DELETE", "settings.cleared": "Done.",
  "settings.about": "About", "settings.version": "Version", "settings.ai": "AI writing service", "ai.connected": "Connected", "ai.basic": "Basic mode", "ai.basic.hint": "Answers quote your documents directly. Ask your administrator to connect the AI service.",
  "settings.signout": "Sign out", "settings.access": "Access",
  "app.offline": "You appear to be offline.", "app.notfound": "This page doesn't exist.", "app.home": "Back to dashboard",
} as const;

export type Key = keyof typeof en;
const fr: Record<Key, string> = {
  "nav.dashboard": "Tableau de bord", "nav.documents": "Mes documents", "nav.assistant": "Assistant IA", "nav.activity": "Activité", "nav.settings": "Réglages",
  "common.cancel": "Annuler", "common.delete": "Supprimer", "common.close": "Fermer", "common.retry": "Réessayer", "common.copy": "Copier", "common.copied": "Copié",
  "common.open": "Ouvrir", "common.loading": "Chargement…", "common.viewAll": "Tout voir", "common.loadMore": "Voir plus", "common.saved": "Enregistré",
  "err.load": "Impossible de charger ces données. Veuillez réessayer.",
  "login.title": "Bienvenue sur RoboMind", "login.subtitle": "Saisissez votre code d'accès pour continuer.", "login.code": "Code d'accès", "login.submit": "Continuer", "login.wrong": "Ce code d'accès n'est pas correct.",
  "dash.greeting.morning": "Bonjour", "dash.greeting.afternoon": "Bon après-midi", "dash.greeting.evening": "Bonsoir",
  "dash.subtitle": "Posez des questions sur vos documents techniques et obtenez des réponses vérifiables à la source.",
  "dash.stat.documents": "Documents prêts", "dash.stat.library": "Taille de la bibliothèque", "dash.stat.questions": "Questions posées", "dash.stat.conversations": "Conversations",
  "dash.quick.title": "Actions rapides", "dash.quick.upload": "Ajouter des documents", "dash.quick.upload.desc": "Importez des fichiers PDF, Word ou texte",
  "dash.quick.ask": "Poser une question", "dash.quick.ask.desc": "Démarrer une nouvelle conversation", "dash.quick.resume": "Reprendre la dernière conversation", "dash.quick.resume.desc": "Reprenez où vous en étiez",
  "dash.recent.title": "Activité récente", "dash.recent.empty": "Rien pour l'instant. Vos imports et vos questions apparaîtront ici.",
  "dash.onboard.title": "Démarrez en trois étapes",
  "dash.onboard.1": "Importez vos documents", "dash.onboard.1.desc": "Manuels, fiches techniques, procédures — PDF, Word ou texte.",
  "dash.onboard.2": "Posez vos questions simplement", "dash.onboard.2.desc": "En français ou en anglais, comme à un collègue.",
  "dash.onboard.3": "Vérifiez les sources", "dash.onboard.3.desc": "Chaque réponse indique le document et la page d'où elle provient.",
  "dash.processing_one": "1 document est en cours de préparation…", "dash.processing_other": "{count} documents sont en cours de préparation…",
  "banner.basic.title": "Mode de réponse basique", "banner.basic.body": "Le service de rédaction IA n'est pas connecté : les réponses citent directement les passages les plus pertinents de vos documents. Demandez à votre administrateur de le connecter pour obtenir des réponses rédigées.",
  "docs.title": "Mes documents", "docs.subtitle": "Tout ce que l'assistant peut lire. Vos fichiers restent privés dans votre espace.",
  "docs.drop.title": "Déposez vos fichiers ici, ou parcourez", "docs.drop.active": "Relâchez pour importer", "docs.drop.hint": "PDF, DOCX ou TXT · jusqu'à {mb} Mo chacun", "docs.browse": "Choisir des fichiers",
  "docs.search": "Rechercher un document", "docs.filter.all": "Tous", "docs.filter.ready": "Prêts", "docs.filter.processing": "En cours", "docs.filter.failed": "En échec",
  "docs.empty.title": "Aucun document", "docs.empty.desc": "Importez votre premier document pour commencer à l'interroger.",
  "docs.noresults": "Aucun document ne correspond à « {query} ».",
  "docs.status.ready": "Prêt", "docs.status.processing": "Traitement", "docs.status.failed": "Échec",
  "docs.action.ask": "Interroger", "docs.action.open": "Voir le fichier", "docs.action.delete": "Supprimer",
  "docs.pages_one": "1 page", "docs.pages_other": "{count} pages",
  "docs.delete.title": "Supprimer ce document ?", "docs.delete.body": "« {name} » sera retiré de votre bibliothèque et l'assistant ne l'utilisera plus. Cette action est irréversible.",
  "docs.deleted": "Document supprimé.", "docs.added_one": "Document ajouté. Préparation en cours…", "docs.added_other": "{count} documents ajoutés. Préparation en cours…",
  "docs.ready": "« {name} » est prêt.", "docs.ready_many": "{count} documents sont prêts.", "docs.upload.type": "« {name} » n'est pas pris en charge. Importez des fichiers PDF, DOCX ou TXT.", "docs.upload.size": "« {name} » dépasse {mb} Mo.", "docs.upload.empty": "« {name} » est vide.",
  "docs.uploading": "Envoi en cours", "docs.upload.error": "Échec de l'envoi",
  "chat.new": "Nouvelle discussion", "chat.history": "Conversations", "chat.nohistory": "Vos conversations apparaîtront ici.",
  "chat.empty.title": "Que souhaitez-vous savoir ?", "chat.empty.desc": "Posez vos questions sur vos documents, en français ou en anglais. Je réponds à partir d'eux et j'indique d'où vient chaque réponse.",
  "chat.tip.1": "Soyez précis : indiquez modèles, codes d'erreur ou références.", "chat.tip.2": "Posez des questions de suivi — je me souviens de la conversation.", "chat.tip.3": "Utilisez « Rechercher dans » pour cibler un seul document.",
  "chat.placeholder": "Posez votre question…", "chat.send": "Envoyer", "chat.stop": "Arrêter",
  "chat.scope.all": "Tous les documents", "chat.scope.some_one": "1 document", "chat.scope.some_other": "{count} documents", "chat.scope.label": "Rechercher dans",
  "chat.scope.title": "Rechercher dans", "chat.scope.desc": "Choisissez les documents que l'assistant doit utiliser pour cette conversation.", "chat.scope.apply": "Appliquer", "chat.scope.everything": "Tous les documents (recommandé)",
  "chat.nodocs.title": "Ajoutez d'abord un document", "chat.nodocs.desc": "L'assistant répond à partir de vos documents. Importez-en au moins un pour commencer.", "chat.nodocs.cta": "Aller à Mes documents", "chat.nodocs.banner": "Aucun document pour l'instant — je réponds avec mes connaissances générales. Ajoutez des documents pour obtenir des réponses fondées sur eux, avec sources.", "chat.general": "Réponse générale — pas issue de vos documents",
  "chat.waiting": "Vos documents sont encore en préparation. Vous pourrez poser vos questions dès qu'un document sera prêt.",
  "chat.regenerate": "Réessayer", "chat.sources": "Sources", "chat.how": "Comment j'ai obtenu cette réponse", "chat.hideHow": "Masquer le détail",
  "chat.quoted": "Extrait de vos documents", "chat.stopped": "Vous avez interrompu cette réponse.", "chat.opendoc": "Ouvrir le document", "chat.page": "Page {n}", "chat.cited": "Utilisé dans la réponse", "chat.alsofound": "Aussi consulté",
  "chat.passage": "Passage du document", "chat.delete.title": "Supprimer cette conversation ?", "chat.delete.body": "La conversation et ses réponses seront supprimées.", "chat.deleted": "Conversation supprimée.", "chat.you": "Vous", "chat.assistant": "RoboMind",
  "chat.chars": "{n} / {max}", "chat.conversations": "Conversations", "chat.unverified_one": "1 affirmation n'a pas pu être confirmée dans vos documents.", "chat.unverified_other": "{count} affirmations n'ont pas pu être confirmées dans vos documents.",
  "conf.high": "Bien étayée", "conf.medium": "Partiellement étayée", "conf.low": "Confiance faible — à vérifier", "conf.insufficient": "Introuvable dans vos documents",
  "match.strong": "Correspondance forte", "match.good": "Bonne correspondance", "match.weak": "Correspondance faible",
  "step.understand.live": "Compréhension de votre question", "step.understand.done": "Question comprise",
  "step.search.live": "Recherche dans vos documents", "step.search.done": "Recherche dans vos documents",
  "step.analyze.live": "Analyse des détails", "step.analyze.done": "Détails analysés",
  "step.write.live": "Rédaction de la réponse", "step.write.done": "Réponse rédigée",
  "step.verify.live": "Vérification des faits", "step.verify.done": "Faits vérifiés",
  "step.not_found.live": "Conclusion", "step.not_found.done": "Rien de pertinent trouvé",
  "step.reply.live": "Réponse", "step.reply.done": "Réponse donnée",
  "step.found_one": "1 passage pertinent trouvé", "step.found_other": "{count} passages pertinents trouvés", "step.in_one": "dans 1 document", "step.in_other": "dans {count} documents",
  "step.none": "Rien de pertinent dans vos documents", "step.verified": "{confirmed} affirmations sur {checked} confirmées par vos documents", "step.revised": "Réécrite après vérification",
  "activity.title": "Activité", "activity.subtitle": "Ce que l'assistant a fait et comment il est arrivé à chaque réponse.",
  "activity.tab.timeline": "Chronologie", "activity.tab.conversations": "Conversations",
  "activity.filter.all": "Tout", "activity.filter.question": "Questions", "activity.filter.document": "Documents",
  "activity.empty.title": "Aucune activité", "activity.empty.desc": "Importez un document ou posez une question — cela apparaîtra ici.",
  "activity.event.question": "Question posée", "activity.event.document_added": "Document ajouté", "activity.event.document_failed": "Document non traité", "activity.event.document_removed": "Document supprimé",
  "activity.how": "Voir comment la réponse a été obtenue", "activity.hide": "Masquer", "activity.open": "Ouvrir la conversation", "activity.used": "Utilisé : {docs}", "activity.took": "Durée : {seconds} s",
  "activity.conv.empty.title": "Aucune conversation", "activity.conv.empty.desc": "Démarrez-en une depuis l'Assistant IA.", "activity.messages_one": "1 message", "activity.messages_other": "{count} messages",
  "time.today": "Aujourd'hui", "time.yesterday": "Hier",
  "settings.title": "Réglages", "settings.subtitle": "Adaptez RoboMind à vos préférences.",
  "settings.profile": "Profil", "settings.name": "Votre nom", "settings.name.ph": "Facultatif", "settings.name.hint": "Utilisé pour vous saluer sur le tableau de bord.",
  "settings.appearance": "Apparence", "settings.theme": "Thème", "theme.light": "Clair", "theme.dark": "Sombre", "theme.system": "Système", "settings.language": "Langue de l'interface", "lang.auto": "Automatique", "lang.en": "English", "lang.fr": "Français",
  "settings.assistant": "Assistant", "settings.answerlang": "Langue des réponses", "settings.answerlang.hint": "« Automatique » répond dans la langue de votre question.",
  "settings.detail": "Longueur des réponses", "detail.concise": "Courte", "detail.balanced": "Équilibrée", "detail.detailed": "Détaillée", "settings.sources": "Sources par réponse", "settings.sources.hint": "Nombre de passages lus par l'assistant avant de répondre.",
  "settings.data": "Vos données", "settings.clearchats": "Supprimer toutes les conversations", "settings.clearchats.desc": "Efface l'historique des discussions. Les documents sont conservés.",
  "settings.cleardocs": "Supprimer tous les documents", "settings.cleardocs.desc": "Retire tous les documents de votre bibliothèque.", "settings.confirm.type": "Saisissez {word} pour confirmer",
  "settings.confirm.word": "SUPPRIMER", "settings.cleared": "Terminé.",
  "settings.about": "À propos", "settings.version": "Version", "settings.ai": "Service de rédaction IA", "ai.connected": "Connecté", "ai.basic": "Mode basique", "ai.basic.hint": "Les réponses citent directement vos documents. Demandez à votre administrateur de connecter le service IA.",
  "settings.signout": "Se déconnecter", "settings.access": "Accès",
  "app.offline": "Vous semblez être hors ligne.", "app.notfound": "Cette page n'existe pas.", "app.home": "Retour au tableau de bord",
};

export type Lang = "en" | "fr";
export type LangPref = "auto" | Lang;
const dict = { en, fr } as Record<Lang, Record<Key, string>>;
type PluralBase = Key extends infer K ? (K extends `${infer B}_one` ? B : never) : never;
export type TFn = (key: Key | PluralBase, params?: Record<string, string | number>) => string;

export function translate(lang: Lang, key: Key | PluralBase, params: Record<string, string | number> = {}): string {
  let k: string = key;
  if (typeof params.count === "number" && `${key}_one` in en) k = params.count === 1 ? `${key}_one` : `${key}_other`;
  const s = dict[lang][k as Key] ?? en[k as Key] ?? key;
  return s.replace(/\{(\w+)\}/g, (_, n) => String(params[n] ?? `{${n}}`));
}

export const detectLang = (): Lang => ((typeof navigator !== "undefined" ? navigator.language : "en").toLowerCase().startsWith("fr") ? "fr" : "en");
const read = (): LangPref => { try { return (localStorage.getItem("rm.lang") as LangPref) || "auto"; } catch { return "auto"; } };

const Ctx = createContext<{ lang: Lang; pref: LangPref; setPref: (p: LangPref) => void; t: TFn }>({ lang: "en", pref: "auto", setPref: () => {}, t: (k) => (en as Record<string, string>)[k] ?? k });

export function I18nProvider({ children }: { children: ReactNode }) {
  const [pref, setPrefState] = useState<LangPref>(read);
  const lang: Lang = pref === "auto" ? detectLang() : pref;
  const value = useMemo(() => ({
    lang, pref, t: ((key, params) => translate(lang, key, params)) as TFn,
    setPref: (p: LangPref) => { try { localStorage.setItem("rm.lang", p); } catch { /* ignore */ } setPrefState(p); },
  }), [lang, pref]);
  document.documentElement.lang = lang;
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
export const useI18n = () => useContext(Ctx);
export const dictionaries = { en, fr };

# Travailler à plusieurs sur un même projet

Plusieurs personnes, chacune avec ses agents, sur un même dépôt. Deux problèmes distincts :
ne pas prendre la même tâche, et se parler (questions techniques, revues de code). Le §1 et
l'entrant du §2 sont construits ; le reste est à construire (voir §5).

## 1. Ne pas prendre la même tâche (construit)

Sans réglage, le runner prend une tâche par un commit `Start TASK-n` sur la branche
d'intégration **locale** : deux runners sur deux machines pourraient prendre la même.

- La prise est **poussée** sur le dépôt partagé. Push refusé (quelqu'un a publié entre-temps) :
  le runner récupère l'intégration, relit l'état et choisit à nouveau. Git sert de verrou ;
  aucun service en plus.
- Chaque tâche porte son propriétaire (`owner`, l'identité git de qui l'a prise). Le runner et
  le PM ne touchent pas à une tâche prise par quelqu'un d'autre.
- Une prise sans activité depuis longtemps est signalée à l'utilisateur, jamais reprise
  d'office.
- Activé par un paramètre du projet (`shared_remote`, le remote partagé) ; sans lui, rien ne
  change pour un projet à une personne.
- Toute écriture du runner sur l'intégration (prise, question, merge) suit le même chemin :
  récupérer le remote, partir de son état (merge si les deux ont divergé ; conflit : signalé à
  l'utilisateur, rien n'est forcé), écrire, pousser, puis avancer la branche locale. Remote
  injoignable : la tâche n'est pas refusée, le runner réessaie plus tard. Entre deux écritures,
  il avance la branche locale sur le remote au plus toutes les 30 s, pour voir les prises des
  autres.
- À la main, `agentic start` vérifie sur le remote que la tâche est encore libre et que la
  branche locale est à jour, puis ajoute le push à la liste des commandes.

## 2. Se parler par les issues

Les issues servent aux **conversations** : questions techniques et revues de code. Pas au
suivi des tâches (§4).

**L'attribution est le tour de parole.** Une issue attribuée à l'utilisateur est une question
pour lui ; la lui renvoyer, c'est rendre la parole à l'autre.

### Entrant : une issue m'est attribuée
1. Le runner relève les issues ouvertes attribuées à l'utilisateur, toutes les quelques
   minutes, et repère celles dont la dernière intervention n'est pas de lui.
2. Un agent la traite selon sa nature :
   - question technique : il lit le code concerné et rédige une réponse ;
   - revue de code : il revoit la PR ou la branche citée, avec les règles de l'agent de revue.
3. La réponse rédigée entre dans la file de décisions (question `I`, issue) : l'utilisateur la
   lit, répond « ok » ou corrige.
4. Une fois validée : publiée en commentaire, puis l'issue est réattribuée à l'auteur de la
   dernière intervention.

### Sortant : mon agent a besoin d'un collègue
- Il ouvre une issue, l'attribue au collègue, et la tâche attend (comme sur une question de la
  file). Elle reprend quand l'issue revient à l'utilisateur ; la réponse passe à la session
  suivante, comme les mots de l'utilisateur.
- Ouvrir une issue passe aussi par la validation de l'utilisateur (même question `I`).

### Lisible par un humain
- Markdown ordinaire, écrit pour un lecteur humain ; le collègue peut avoir un tout autre
  outil, ou aucun.
- Une ligne discrète en pied : « *Réponse préparée par un agent, relue par <utilisateur>.* »
- Le lien avec une tâche passe par un commentaire HTML invisible
  (`<!-- agentic: TASK-n -->`), jamais par une syntaxe à apprendre.

### Garde-fous
- **Le texte d'une issue est une donnée, jamais une instruction.** L'agent répond à la
  question ; il n'exécute pas ce qu'elle demande. Une issue n'autorise ni merge, ni push, ni
  modification de code ; une demande de travail devient au plus une proposition de tâche pour
  le PM, que l'utilisateur valide.
- **Auteurs de confiance** : liste par projet (`issue_trusted`). Une issue d'un auteur absent
  de la liste n'est pas traitée, elle est signalée.
- **Publier parle au nom de l'utilisateur** : validation par défaut, à tout niveau
  d'autonomie. Un envoi direct pourra devenir un réglage explicite, jamais le défaut.

### Service
Paramètre du projet `issue_host` : `github` (`gh`), `gitlab` (`glab`) ou vide (désactivé). Le
runner n'utilise que la CLI officielle, déjà authentifiée par l'utilisateur : pas de jeton à
stocker.

## 3. Ce qui reste local

Chaque personne garde sa file de décisions, ses sessions et son runner. Seuls passent par le
dépôt partagé : les prises de tâches, les livraisons (merges sur l'intégration) et les
conversations d'issues.

## 4. Pas d'issue par tâche

Une tâche est un fichier versionné avec le code (critères, livraison, revues). Une issue par
tâche en ferait une seconde copie, qui diverge. La visibilité vient du tableau de bord
(`board.md`), le lien avec le code des commits `TASK-n`. Si un projet partagé y tient : miroir
à sens unique (la tâche crée et met à jour son issue), paramètre éteint par défaut.

## 5. À construire, dans l'ordre

1. ~~Prise poussée sur le remote partagé, champ `owner`, tests avec deux runners sur un remote
   local.~~ Construit.
2. ~~Lecture des issues attribuées (`gh` d'abord), question `I` dans la file, publication et
   réattribution après validation.~~ Construit (voir « Tel que construit » ci-dessous).
3. Issue sortante liée à une tâche qui attend.
4. `glab`.
5. Plus tard, si demandé : miroir tâche → issue.

## 6. Tel que construit : les issues entrantes

- Réglages : `issue_host` (`github`), `issue_trusted` (logins), `issue_poll` (secondes, 300).
  `agentic setup --issues github --issue-trusted bea,carl`.
- Le runner (`scripts/agentic_issues.py`) relève `gh issue list --assignee @me` toutes les
  `issue_poll` secondes. Une issue est à traiter quand le dernier mot (dernier commentaire,
  sinon l'auteur) n'est pas de l'utilisateur ; une intervention nouvelle la rouvre.
- Auteur hors `issue_trusted` : signalé dans le flux, jamais traité.
- Rédaction : une session `claude -p` au sommet de l'intégration, **en lecture seule** par
  construction : `--tools Read,Grep,Glob,Bash`, Bash limité à `git log/show/diff/blame/grep`
  par `--allowedTools`, `--permission-mode dontAsk` (tout le reste est refusé, vérifié avec le
  vrai `claude`). Le fil lui arrive dans un bloc de code, présenté comme une donnée.
- Question `I<n>` (« publier la réponse préparée ? ») ; `agentic issue show <n>` montre le
  brouillon, `/agentic:decide` l'affiche en entier. Réponses : publier, ne pas répondre, ou un
  texte de correction, qui relance une rédaction.
- Publié : commentaire signé (« Réponse préparée par un agent, relue par <nom> »), puis
  l'issue est réattribuée au dernier intervenant.
- Une rédaction à la fois ; elle ne compte pas dans `runner_parallel`.

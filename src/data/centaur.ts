export const claims = {
  headline: "Spend judgment where it counts.",
  summary: "The Centaur is a way to work with AI. A person decides what is worth doing, what must hold, and what would count as success. Agents do the work. Independent evidence tells you whether it worked.",
};
/* The herd: every tool with its job title. The home page and the Markdown versions both read this list.
   Every tool has a page here. A tool's own site or public source is linked from its page. */
export const herd: {name: string; title: string; kind: string; line: string; href: string; more: string; markdownTitle?: string}[] = [
  {name:'Chiron', title:'The Software Builder', kind:'Software', href:'/chiron/', more:'How Chiron works', line:'Move engineering judgment out of the review queue and into intent, contracts, and independent acceptance.'},
  {name:'Hylonome', title:'The Design Keeper', kind:'Design', href:'/hylonome/', more:'How Hylonome works', line:'Record why a design works so the next change can preserve it without asking someone to redesign the whole product.'},
  {name:'Agora', title:'The Attention Manager', kind:'Attention', href:'/agora/', more:'How Agora works', line:'Put human decisions first, and show how fast finished work is arriving.'},
  {name:'Argus', title:'The Watcher', kind:'Follow-through', href:'/argus/', more:'How Argus works', line:'Look every five minutes at what an agent is waiting for, and tell it when that changes or stays quiet too long.'},
  {name:'Synedrion', title:'The Work Planner', kind:'Coordination', href:'/synedrion/', more:'See what works today', line:'Turn a request into a plan, wait for a person\'s yes, then give each task to one worker until it is proven done.'},
  {name:'Nessus', title:'The Permission Guard', kind:'Consent', href:'/nessus/', more:'See what works today', line:'Answer an agent\'s request from its owner\'s own rules, and ask the owner when no rule settles it.'},
  {name:'Pholus', title:'The Drift Watcher', kind:'Architecture', href:'/pholus/', more:'See what works today', line:'Report where merged code has drifted from what was agreed. Repairing it independently is still a goal.'},
  {name:'Thesmos', title:'The rulebook', markdownTitle:'the rulebook', kind:'Law', href:'/thesmos/', more:'Explore the prototype', line:'Write a rule down once, with its reason and what to do instead, and check agents\' edits against it.'},
  {name:'Bianor', title:'The Message Carrier', kind:'Connection', href:'/bianor/', more:'Explore Bianor', line:'Hold messages for a service or agent behind a network boundary until it collects them.'},
  {name:'Aphros', title:'The Local Knowledge Keeper', kind:'Personal Memory', href:'/aphros/', more:'How Aphros works', line:'Keep what you know and decide on your own machine, and let connected agents read it and add to it.'},
  {name:'Bythos', title:'The Shared Knowledge Keeper', kind:'Company Memory', href:'/bythos/', more:'See where it stands', line:'Give coding sessions the company\'s direction, architecture, standards and history. In development.'},
  {name:'Elatus', title:'The Rules Engine', kind:'Authority', href:'/elatus/', more:'How Elatus works', line:'Check each thing an agent tries against rules you wrote. A wider plan, one authority across services, is paused.'},
  {name:'Petraeus', title:'The Credential Custodian', kind:'Secrets', href:'/petraeus/', more:'See the first slice', line:'A first try at letting an agent use a named secret without handing it the value. Not ready for real secrets.'},
  {name:'Amphithemis', title:'The Contract Architect', kind:'Contracts', href:'/amphithemis/', more:'How Amphithemis works', line:'Agree what each part must do, and write its tests, before any agent writes the code.'},
  {name:'Teleboas', title:'The Feature Desk', kind:'Requests', href:'/teleboas/', more:'See the prototype', line:'Take an order for a software change in plain words, show the plan, and wait for a person\'s yes.'},
  {name:'Nephele', title:'The machine lender', markdownTitle:'the machine lender', kind:'Machines', href:'/nephele/', more:'How Nephele works', line:'Lend a cloud machine to one person, for one piece of work, until a set time. Then end it.'},
  {name:'Cyllarus', title:'The Ticket Keeper', kind:'Tickets', href:'/cyllarus/', more:'How Cyllarus works', line:'Move a ticket only when there is proof, ask a person about the rest, and write down why.'},
  {name:'Ocyrrhoe', title:'The Model Trainer', kind:'Learning', href:'/ocyrrhoe/', more:'How Ocyrrhoe works', line:'Train a small model on a large one\'s answers, with an option to require proof before it answers.'},
  {name:'Asbolus', title:'The Engineering Analyst', kind:'Performance', href:'/asbolus/', more:'How Asbolus works', line:'Prepare for one-to-ones, keep track of goals and write team reports from the terminal.'},
];
const practice = {href:'/practice/', title:'Human in the loop', label:'The practice'};
const essays = {href:'/writing/', title:'Writing', label:'Essays'};
/* The top menu. The tools are listed at the foot of every page, because all their names don't fit in the menu. */
export const menu = [practice, {href:'/#herd', title:'The herd', label:'The herd'}, essays];
export const startPages = [practice, essays];
/* Every page, in reading order: the sitemap and the Markdown versions read this list. */
export const pages = [practice, ...herd.map(t => ({href:t.href, title:t.name, label:t.name})), essays];
export const projectRepositories = {
  chiron: {href:'https://github.com/wandercom/chiron', label:'Chiron repository (public)'},
  hylonome: {href:'https://github.com/wandercom/hylonome', label:'Hylonome repository (public)'},
  bianor: {href:'https://github.com/wandercom/bianor', label:'Bianor repository (public)'},
  aphros: {href:'https://github.com/wandercom/kindex', label:'Aphros repository, named Kindex (public)'},
  bythos: {href:'https://github.com/wandercom/kinbase', label:'Bythos repository, named Kinbase (public)'},
  elatus: {href:'https://github.com/wandercom/signet-eval', label:'Elatus repository, named signet-eval (public)'},
  elatusPrototype: {href:'https://github.com/wandercom/signet', label:'Signet prototype repository (public; paused)'},
  amphithemis: {href:'https://github.com/wandercom/pact', label:'Amphithemis repository, named Pact (public)'},
  ocyrrhoe: {href:'https://github.com/wandercom/apprentice', label:'Ocyrrhoe repository, named Apprentice (public)'},
  asbolus: {href:'https://github.com/wandercom/ascend', label:'Asbolus repository, named Ascend (public)'},
  agora: {href:'https://github.com/wandercom/agora', label:'Agora repository (private; access required)'},
  synedrion: {href:'https://github.com/wandercom/synedrion', label:'Synedrion repository (private; access required)'},
  pholus: {href:'https://github.com/wandercom/pholus', label:'Pholus repository (private; access required)'},
  thesmos: {href:'https://github.com/wandercom/thesmos', label:'Thesmos repository (private; access required)'},
} as const;
const ln = 'https://www.linkedin.com/pulse/';
const labs = 'https://labs.wander.com/blogs/';
export const featuredArticle = {title:'Productivity', date:'2026-12-11', source:'LinkedIn', href:ln+'productivity-jeremy-mcentire-sna1c', note:'When the busy work goes away, executive function is still scarce. Protect the workstreams a person can hold, and judge what ships rather than whether their dot is green.'};
export const articles = [
 featuredArticle,
 {title:'Seeing the Forest', date:'2026-12-07', source:'LinkedIn', href:ln+'seeing-forest-jeremy-mcentire-mphzc', note:'The judgment that makes automation safe often happened long before someone hit Run.'},
 {title:'Codified Boundaries for AI', date:'2026-12-05', source:'LinkedIn', href:ln+'codified-boundaries-ai-jeremy-mcentire-spbec', note:'Faster production moves the bottleneck into review and rebasing when agents cannot read ownership boundaries.'},
 {title:'The Art of the Test', date:'2026-10-29', source:'Wander Labs', href:labs+'the-art-of-the-test', note:'A test should survive a change in implementation and fail when a promise is broken.'},
 {title:'The Swarm Needs a General', date:'2026-10-12', source:'Wander Labs', href:labs+'the-swarm-needs-a-general', note:'Several correct pieces still fail together when nobody is responsible for how they meet.'},
 {title:'The Most Expensive Place to Put an Engineer', date:'2026-10-08', source:'Wander Labs', href:labs+'the-most-expensive-place-to-put-an-engineer', note:'The review queue makes an engineer pay for the same problem twice. Spend the judgment before the code exists.'},
 {title:'A Bright Idea (and where to put it)', date:'2026-09-27', source:'LinkedIn', href:ln+'bright-idea-where-put-jeremy-mcentire-t4ugc', note:'A good idea should find its place without derailing the work already in progress.'},
 {title:'Discovering Excellence', date:'2026-09-12', source:'LinkedIn', href:ln+'discovering-excellence-jeremy-mcentire-zvdqc', note:'Experience shows up in the plausible work an expert knows not to do.'},
 {title:'Be Careful What You Wish For', date:'2026-09-06', source:'LinkedIn', href:ln+'careful-what-you-wish-jeremy-mcentire-9rfdc', note:'Making production cheaper exposes the decisions and constraints that were limiting it all along.'},
 {title:'The Factory runs on BITs', date:'2026-09-04', source:'Wander Labs', href:labs+'the-factory-runs-on-bits', note:'Existing code can show what happened without telling an agent which behavior was intended.'},
 {title:'Contracts Before Code', date:'2026-06-12', source:'Wander Labs', href:labs+'contracts-before-code', note:'Independent teams move faster when the promises between their services are settled before they start.'},
 {title:'The New Pareto Principle', date:'2026-02-27', source:'LinkedIn', href:ln+'new-pareto-principle-jeremy-mcentire-kbfyc', note:'A human and a computer become a better team when their process puts each where it changes the result.'},
];
export const essaysByPath = ['Productivity','The New Pareto Principle','Discovering Excellence','Codified Boundaries for AI','The Most Expensive Place to Put an Engineer','The Art of the Test'].map(title => {
  const article = articles.find(a => a.title === title);
  if (!article) throw new Error('Unknown Centaur reading-path article: '+title);
  return article;
});
export const formatDate = (date: string) => new Intl.DateTimeFormat('en-US',{month:'short',day:'numeric',year:'numeric',timeZone:'UTC'}).format(new Date(date+'T00:00:00Z'));

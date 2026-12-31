export const claims = {
  headline: "Spend judgment where it counts.",
  summary: "The Centaur is a way to work with AI. A person decides what is worth doing, what must hold, and what would count as success. Agents do the work. Independent evidence tells you whether it worked.",
};
export const pages = [
  {href:'/practice/', title:'Human in the loop', label:'The practice'},
  {href:'/chiron/', title:'Chiron', label:'Chiron'},
  {href:'/hylonome/', title:'Hylonome', label:'Hylonome'},
  {href:'/agora/', title:'Agora', label:'Agora'},
  {href:'/synedrion/', title:'Synedrion', label:'Synedrion'},
  {href:'/bianor/', title:'Bianor', label:'Bianor'},
  {href:'/nessus/', title:'Nessus', label:'Nessus'},
  {href:'/thesmos/', title:'Thesmos', label:'Thesmos'},
  {href:'/pholus/', title:'Pholus', label:'Pholus'},
  {href:'/writing/', title:'Writing', label:'Essays'}
];
/* The herd: every tool with its job title. The home page and the Markdown versions both read this list.
   A tool with its own page here links to it; one with a site or public source elsewhere links there; the rest have no link. */
export const herd: {name: string; title: string; kind: string; line: string; href?: string; more: string; markdownTitle?: string}[] = [
  {name:'Chiron', title:'The Software Builder', kind:'Software', href:'/chiron/', more:'How Chiron works', line:'Move engineering judgment out of the review queue and into intent, contracts, and independent acceptance.'},
  {name:'Hylonome', title:'The Design Keeper', kind:'Design', href:'/hylonome/', more:'How Hylonome works', line:'Record why a design works so the next change can preserve it without asking someone to redesign the whole product.'},
  {name:'Agora', title:'The Attention Manager', kind:'Attention', href:'/agora/', more:'How Agora works', line:'Put human decisions first and make progress, velocity and changing project motion visible.'},
  {name:'Synedrion', title:'The Work Planner', kind:'Coordination', href:'/synedrion/', more:'Explore the research', line:'Let local initiative and emergent discovery work together without losing accountable ownership.'},
  {name:'Nessus', title:'The Permission Guard', kind:'Consent', href:'/nessus/', more:'Explore the prototype', line:'Make consequential requests legible, carry decisions forward and preserve the owner\'s authority.'},
  {name:'Pholus', title:'The Drift Watcher', kind:'Architecture', href:'/pholus/', more:'Explore the research', line:'Recover the architectural promise, detect drift and turn independently verified repairs into lasting safeguards.'},
  {name:'Thesmos', title:'The rulebook', markdownTitle:'the rulebook', kind:'Law', href:'/thesmos/', more:'Explore the prototype', line:'Write a rule down once, with its reason and what to do instead, and check agents\' edits against it.'},
  {name:'Bianor', title:'The Message Carrier', kind:'Connection', href:'/bianor/', more:'Explore Bianor', line:'Make services and agents externally reachable through gated routing, with scoped channels for collaboration.'},
  {name:'Aphros', title:'The Local Knowledge Keeper', kind:'Personal Memory', href:'https://kindex.tools/', more:'Visit project site', line:'Keep what you know and decide on your own machine, and let connected agents read it and add to it.'},
  {name:'Bythos', title:'The Shared Knowledge Keeper', kind:'Company Memory', href:'https://kinbase.tools/', more:'Visit project site', line:'Give coding sessions the company\'s direction, architecture, standards and history. In development.'},
  {name:'Elatus', title:'The Rules Engine', kind:'Authority', href:'https://signet.tools/', more:'Visit project site', line:'Set what your agent may do and approve the exceptions one at a time. A research prototype, now paused.'},
  {name:'Petraeus', title:'The Credential Custodian', kind:'Secrets', more:'Early prototype', line:'A first try at letting an agent use a named secret without handing it the value. Not ready for real secrets.'},
  {name:'Amphithemis', title:'The Contract Architect', kind:'Contracts', href:'https://exemplar.tools/pact/', more:'Visit project site', line:'Agree what each part must do, and write its tests, before any agent writes the code.'},
  {name:'Teleboas', title:'The Feature Desk', kind:'Requests', more:'Early prototype', line:'Take an order for a software change in plain words, show the plan, and wait for a person\'s yes.'},
  {name:'Nephele', title:'The machine lender', markdownTitle:'the machine lender', kind:'Machines', more:'Early prototype', line:'Lend a cloud machine to one person, for one piece of work, until a set time. Then end it.'},
  {name:'Cyllarus', title:'The Ticket Keeper', kind:'Tickets', more:'Early prototype', line:'Move a ticket only when there is proof, ask a person about the rest, and write down why.'},
  {name:'Ocyrrhoe', title:'The Model Trainer', kind:'Learning', href:'https://github.com/wandercom/apprentice', more:'See the source', line:'Train a small model on a large one\'s answers, and hand it more work as it proves itself.'},
  {name:'Asbolus', title:'The Engineering Analyst', kind:'Performance', href:'https://github.com/wandercom/ascend', more:'See the source', line:'Prepare for one-to-ones, keep track of goals and write team reports from the terminal.'},
];
export const projectRepositories = {
  chiron: {href:'https://github.com/wandercom/chiron', label:'Chiron repository (public)'},
  hylonome: {href:'https://github.com/wandercom/hylonome', label:'Hylonome repository (public)'},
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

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

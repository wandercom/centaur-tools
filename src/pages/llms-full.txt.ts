import type { APIRoute } from 'astro';
import {claims, pages, articles, projectRepositories} from '../data/centaur';
export const GET: APIRoute = () => new Response([
  '# Centaur: '+claims.headline, '', claims.summary, '',
  '## Practice', 'Define the result, the boundaries, and the acceptance evidence before work starts. Interrupt for material human decisions. Keep status and evidence available without requiring continuous attention.',
  '', '## Chiron', 'A software factory with separate implementation, independent testing, validation, and orchestration roles. Evidence supports acceptance; project release authority remains separate.',
  '', '## Hylonome', 'Reusable, versioned design language grounded in human review. Separate measurements from inferred design roles and check the rendered result.',
  '', '## Agora', 'Attention management for people working with agents. Progress against versioned scope, velocity, acceleration and jerk are design directions for making changing project motion visible. Missing evidence is unknown, not zero. Priority first, then project; human decisions stay human. Private beta. Intended home: agora.centaur.tools, not yet publicly available.',
  '', '## Synedrion', 'Research prototype exploring local-first governance, stigmergic discovery and emergence for accountable agent coordination. Early offline fixture validation; no production swarm or measured productivity claim.',
  '', '## Bianor', 'Formerly Herald: gated external routing for services and agents. Scoped collaboration channels are one use case, with membership, invitations, messages, replies and revocation. Independent participants retain their own identity and context. Early local prototype; an initial Wander staff pilot on Google Cloud, organizational Google single sign-on and per-user usage attribution remain in development. Collaboration with invited friends’ agents is a future direction; guest access is not yet available.',
  '', '## Nessus', 'Early research prototype exploring scoped authorization and decision continuity. Genuine uncertainty is escalated to the accountable owner. Early live validation recognized a confirmation and escalated without proceeding; qualification is ongoing.',
  '', '## Pholus', 'Autonomous specification synthesis and verification system in development, spanning specification mining, architectural review, drift and slop detection, independently verified repair and regression prevention. Inferred invariants require provenance and appropriate owner decisions. Pholus is designed to work with Chiron, Kindex/Kinbase, Synedrion and Agora, drawing runtime evidence from observability; Feature Builder 3000 remains separate. Research and development direction, not a released production system.',
  '', '## Project repositories', ...Object.values(projectRepositories).map(p=>'- ['+p.label+']('+p.href+')'),
  '', '## Research software', '- [Stigmergy (public research software)](https://github.com/jmcentire/stigmergy)',
  '', '## Pages', ...pages.map(p=>'- ['+p.title+'](https://centaur.tools'+p.href+')'),
  '', '## Essays by Jeremy McEntire', ...articles.map(a=>'- ['+a.title+']('+a.href+') ('+a.date+'; '+a.source+'): '+a.note), '',
].join('\n'), {headers:{'Content-Type':'text/markdown; charset=utf-8','Vary':'Accept'}});

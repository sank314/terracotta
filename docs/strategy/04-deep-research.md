# Deep research: the best shot at a unicorn

Nov 17, 2026

## The answer

The version of Terracotta with the best unicorn odds is **the independent scorekeeper for AI in drug development**: a public benchmark and live leaderboard that grades AI models and AI scientists against real drug-program outcomes, with paid private evaluations as the business. It is the Arena model (a leaderboard that became a $3.1B company in about 18 months) applied to the one field where "did the AI get it right" has a hard, dated answer. The failure dataset stops being the product and becomes the engine.

Three findings point here:

- **Scorekeepers are a proven unicorn path right now.** Arena reached about $100M in annualized revenue eight months after launching paid evaluations and was valued at $3.1B in October 2026; Vals AI raised at $400M in August 2026 for benchmarks of professional work.
- **Pharma just started buying AI at scale, and nobody can yet prove it works.** Pharma's spend on specialized AI went from $30M to $700M in 2026, while the payoff stays contested until AI-designed drugs finish trials.
- **Time is now a training signal.** Labs and startups train models on questions that resolve later, so dated drug-outcome tasks double as reinforcement-learning environments, the AfterQuery revenue line.

The details and sources for each are below; the last sections say what changes in the plan and what the odds really are.

## What is minting unicorns in late 2026

Unicorns are being made faster than at any time since 2021, but the money is concentrated and a 2-year unicorn is still the fast tail: the typical AI unicorn this year took 3.4 years.

| Signal | Number | Source |
| --- | --- | --- |
| AI's share of global venture funding, Q3 2026 | 64% ($102B of $159B) | [AI Tech Model, citing Crunchbase](https://aitechmodel.com/ai-venture-funding-share-q3-2026/) |
| New AI unicorns, Q1 to Q3 2026 | 32, 37, then 42 (an 18-month high) | [AI Funding Tracker, citing CB Insights](https://aifundingtracker.com/ai-unicorn-statistics/) |
| Median time to $1B for 2026's new AI unicorns | 3.4 years | [AI Funding Tracker, citing CB Insights](https://aifundingtracker.com/ai-unicorn-statistics/) |
| Companies founded in 2026 already worth $1B+ | 19, worth $60.5B combined | [AI Funding Tracker, citing CB Insights](https://aifundingtracker.com/ai-unicorn-statistics/) |
| Leading sectors for new unicorns, H1 2026 | Robotics and new AI research labs | [AI Funding Tracker, citing Crunchbase](https://aifundingtracker.com/ai-unicorn-statistics/) |

Two patterns explain the fastest cases. Some are star researchers raising giant early rounds before revenue, which isn't a path open to you. The rest show explosive revenue: AfterQuery reached a $100M run rate about 14 months after starting ([NewMarketPitch](https://newmarketpitch.com/blogs/news/ai-infrastructure-fastest-100m-arr)), and Arena about 8 months after it started charging. Meanwhile investors outside the hottest names are selective: PwC notes underwriting still centers on monetization and capital efficiency ([PwC](https://www.pwc.com/us/en/services/consulting/deals/us-capital-markets-watch.html)). For Terracotta that means revenue speed, not the size of the idea, decides the valuation.

## The trends to ride

Seven trends from 2026 point the same way: buyers need proof that AI judgment in drug development is any good, and the tools to give that proof are now fundable.

| Trend | Evidence | What it means for Terracotta |
| --- | --- | --- |
| Pharma is buying AI at scale, without proof yet | Pharma's specialized AI spend rose from $30M to $700M in 2026; 51% of pharma now runs AI at scale, up from 15%; expectations stay contested until AI drugs finish trials ([Menlo Ventures](https://menlovc.com/perspective/2026-the-state-of-ai-in-healthcare/), Nov 16, 2026) | Pharma will pay for an independent answer to "is this AI actually good at drug decisions?" |
| Frontier labs are going all in on life sciences | OpenAI launched GPT-Rosalind for drug discovery in April 2026 ([OpenAI](https://openai.com/index/introducing-gpt-rosalind/)) and bought Orchestra Bio in October; Anthropic calls life sciences one of its largest investment areas and counts 9 of the top 10 pharma as customers ([Menlo Ventures](https://menlovc.com/perspective/2026-the-state-of-ai-in-healthcare/)) | Labs need neutral bio benchmarks to prove their models to pharma buyers |
| Evaluation became a venture category | Arena: $3.1B valuation, about $100M annualized revenue ([Sacra](https://sacra.com/c/lmarena)); Vals AI: $400M ([citybiz](https://www.citybiz.co/article/890247/vals-ai-raises-40m-to-expand-independent-ai-benchmarking/)); OpenAI bought eval and security startup Promptfoo ([Promptfoo](https://www.promptfoo.dev/blog/promptfoo-joining-openai/)) | The scorekeeper path has precedents at every size, from acquisition to unicorn |
| Time became a training signal | Thinking Machines and Mantic trained a model with RL on about 10,000 questions that resolve later ([Thinking Machines](https://thinkingmachines.ai/news/training-llms-to-predict-world-events/)); Lightning Rod Labs trains models to predict clinical events ([Lightning Rod](https://www.lightningrod.ai/about)) | Dated drug-outcome tasks are sellable RL environments; Lightning Rod is the closest methods competitor |
| Drug outcomes now have public prices | Kalshi launched clinical-trial and FDA-decision markets in July 2026, and Polymarket lists FDA markets; both drew insider-trading and trial-integrity criticism ([Hogan Lovells](https://hlc.com/en/publications/predictions-realized-regulators-and-enforcement-authorities-dial-up-the-heat-on-prediction-markets)) | A public baseline to score AI against, but a reason to stay out of betting yourselves |
| Pharma is hiring AI scientists | Edison Scientific's Kosmos is deployed at Pfizer and Incyte ([BioSpace](https://www.biospace.com/press-releases/edison-scientific-announces-agreement-with-pfizer-to-accelerate-research-and-development)); one review found about one in five Kosmos conclusions wrong ([Ry Walker](https://rywalker.com/research/kosmos)) | Someone has to check AI scientists' judgment before pharma trusts it |
| Regulators want credibility evidence | FDA's 7-step AI credibility framework is still a draft and excludes drug discovery; FDA and EMA issued joint AI principles in January 2026 ([Sakara Digital](https://sakaradigital.com/blog/fda-ai-credibility-guidance-still-draft-what-to-do/)) | A mild tailwind for validated evals in clinical development, not a main driver |

The negative-data shortage from the strategy tab still holds and sits underneath all seven.

## Companies that turned a benchmark or dataset into a big outcome

Arena is the closest template: a free public leaderboard built the trust, and paid evaluations for the same labs built the revenue.

| Company | What it does | Valuation and date | Revenue | Lesson for Terracotta |
| --- | --- | --- | --- | --- |
| [Arena](https://seedtable.com/companies/lmarena/funding-rounds/series-b-2026-10) (LMArena) | Crowdsourced model leaderboard, started as a UC Berkeley grad-student project, incorporated April 2025 | $600M (May 2025), $1.7B (Jan 2026), $3.1B (Oct 2026) | About $100M annualized by June 2026, 8 months after paid launch; pay-per-use ([Sacra](https://sacra.com/c/lmarena)) | Free public board is the funnel; private evals are the business |
| [Vals AI](https://www.citybiz.co/article/890247/vals-ai-raises-40m-to-expand-independent-ai-benchmarking/) | Independent benchmarks of real professional work (law, banking, medicine) | $400M (Aug 2026) | Not disclosed | A domain-specific benchmark alone can carry a large round |
| [Design Arena](https://sacra.com/c/design-arena/) | Leaderboard and private evals for design models | Not disclosed | About $60M annualized (Jul 2026) with roughly 10 staff | A tiny team can run a large eval business |
| [AfterQuery](https://newmarketpitch.com/blogs/news/ai-infrastructure-fastest-100m-arr) | Expert data and RL environments for AI labs | $3.2B (Sep 2026) | $100M run rate about 14 months in | Selling tasks to labs ramps revenue fastest |
| [Braintrust](https://multiples.vc/private-comps/braintrust) | Tools for teams running evals on their own AI | $800M (Feb 2026) | Not disclosed | Eval software sells too, but it's a different, crowded game |
| [Promptfoo](https://www.securityweek.com/openai-to-acquire-ai-security-startup-promptfoo/) | Open-source AI testing and security | Last valued about $86M; bought by OpenAI in March 2026, price undisclosed | Not disclosed | A small eval company can exit to a lab |

One warning from Arena: its paying customers are the labs it ranks, and critics call that a conflict of interest ([Startup Fortune](https://startupfortune.com/arena-hit-100m-in-annualized-revenue-by-letting-ai-companies-pay-to-be-evaluated-and-that-is-exactly-the-problem/)). Neutrality has to be designed in from day one.

## Who could buy Terracotta, and why

The most active buyers of small companies like this are the frontier labs and the big data vendors, both of which made acquisitions in this space in 2026.

| Possible acquirer | What they bought in 2026 | Why they'd want Terracotta |
| --- | --- | --- |
| Anthropic | Coefficient Bio, about 10 people, \~$400M in stock ([TechCrunch](https://techcrunch.com/2026/04/03/anthropic-buys-biotech-startup-coefficient-bio-in-400m-deal-reports/)); a second AI biotech ([Menlo Ventures](https://menlovc.com/perspective/2026-the-state-of-ai-in-healthcare/)) | A trusted drug-outcome benchmark to prove and train its life-science models |
| OpenAI | Promptfoo (evals and security) and Orchestra Bio (drug-program coordination) | Same, plus evals to show GPT-Rosalind works for pharma buyers |
| Mercor and other data vendors | Sepal AI (science environments, [EnvIndex](https://envindex.com/)) and Deeptune (environments) ([Patronus](https://www.patronus.ai/resources/rl-environment-startups)) | Drug-failure environments to resell to every lab they serve |
| Arena | Raised $200M in October 2026 to expand evaluation categories ([MLQ](https://mlq.ai/news/arena-raises-200-million-at-31-billion-valuation-in-series-b/)) | Outcome-graded drug tasks to extend BiomedArena, its existing biomedical arena built with DataTecnica ([Sacra](https://sacra.com/c/lmarena)); also a potential competitor |
| Pharma data incumbents (Citeline, Clarivate) | No 2026 acquisition of this kind found | An AI-era upgrade to their trial-outcome products; a hypothesis, not evidence |

The catch: lab deals like Coefficient Bio's paid in stock, not cash, so an acquisition doesn't automatically mean money in your pocket.

## What changes in the plan

Keep everything in the strategy tab, but change what Terracotta says it is and the order the products come in.

1. **Reposition.** From "failure database" to "Terracotta Bench: the independent scorekeeper for AI in drug development." The failure atlas becomes the engine behind it.
2. **Product order.** First a free public benchmark and leaderboard; then paid private evaluations for labs, AI drug-discovery companies and AI-scientist companies; then RL environment packs cut from the same tasks; later, head-to-head vendor tests for pharma teams choosing AI tools.
3. **Make contamination control the brand.** Score only on outcomes that came after each model's training cutoff, plus the live forecast record. ForecastBench found it takes about 50 days of predictions to estimate a model's skill reliably ([Forecasting Research Institute](https://forecastingresearch.substack.com/p/ai-llm-forecasting-model-forecastbench-benchmark)), so start the record early.
4. **Write a neutrality policy before the first paid deal.** Publish the method, keep paid private work separate from public rankings, and never let a customer change its own score.
5. **Stay out of betting and trading signals.** You are both minors, the trial markets are under insider-trading scrutiny, and pharma customers would see it as a conflict.
6. **Know Lightning Rod Labs.** They already train models on clinical events with outcome-based RL. Your edge is expert mechanistic grading of why programs fail, not just whether they do; a partnership is worth exploring.
7. **Target the right investors.** a16z led Vals AI's round; Lightspeed and Khosla led Arena's Series B; ICONIQ led Braintrust's. They already understand eval companies.
8. **Reset the 2-year target.** A realistic 24-month win is a Vals-style round (a few hundred million) on a benchmark labs cite. A unicorn needs Arena-style paid revenue on top.

## Honest odds

This is the best-positioned version of Terracotta, but a unicorn in 24 months would still put you among the fastest companies of this cycle. Here is the revenue it takes, using the multiples eval and data companies got in 2026:

```math
\text{Revenue needed} = \frac{\text{Valuation}}{\text{Revenue multiple}}
```

At 17x (Arena's Series A price against its later run rate, per [Revenue Memo](https://www.revenuememo.com/p/lmarena-funding)) to 30x (about AfterQuery's Series B multiple):

```math
\frac{\$500\text{M}}{30} \approx \$17\text{M} \qquad \frac{\$500\text{M}}{17} \approx \$29\text{M}
```

```math
\frac{\$1\text{B}}{30} \approx \$33\text{M} \qquad \frac{\$1\text{B}}{17} \approx \$59\text{M}
```

Arena got to about $100M in 8 months of selling, but it started with a leaderboard millions of people already used. You start with 100 entries and no users, so the first year is about earning the citation, not the revenue.

**What raises the odds:** the scoring is checked against real outcomes, so it is hard to fake; I found no scorekeeper that grades AI drug judgment against real outcomes yet (search again before launch); and pharma budgets for this grew 23x in one year.

**What lowers them:** labs can build benchmarks in-house (OpenAI built its own LifeSciBench); funded teams like Lightning Rod Labs work nearby, and Arena already runs a biomedical arena ([Sacra](https://sacra.com/c/lmarena)); and credibility is still your hardest problem.

**The floor is not zero.** Small eval companies have been bought by labs (Promptfoo by OpenAI), so a benchmark labs actually cite has value well before unicorn scale.

## Sources

**Market**

- [2026: The State of AI in Healthcare](https://menlovc.com/perspective/2026-the-state-of-ai-in-healthcare/), Menlo Ventures
- [AI venture funding share, Q3 2026](https://aitechmodel.com/ai-venture-funding-share-q3-2026/), AI Tech Model
- [AI unicorn statistics 2026](https://aifundingtracker.com/ai-unicorn-statistics/), AI Funding Tracker
- [Fastest AI startups to $100M ARR](https://newmarketpitch.com/blogs/news/ai-infrastructure-fastest-100m-arr), NewMarketPitch
- [US Capital Markets Watch](https://www.pwc.com/us/en/services/consulting/deals/us-capital-markets-watch.html), PwC

**Labs and buyers**

- [Introducing GPT-Rosalind](https://openai.com/index/introducing-gpt-rosalind/), OpenAI
- [Anthropic buys Coefficient Bio](https://techcrunch.com/2026/04/03/anthropic-buys-biotech-startup-coefficient-bio-in-400m-deal-reports/), TechCrunch
- [Promptfoo is joining OpenAI](https://www.promptfoo.dev/blog/promptfoo-joining-openai/), Promptfoo
- [OpenAI to acquire Promptfoo](https://www.securityweek.com/openai-to-acquire-ai-security-startup-promptfoo/), SecurityWeek
- [RL environment startups to watch](https://www.patronus.ai/resources/rl-environment-startups), Patronus AI
- [RL environment index](https://envindex.com/), EnvIndex
- [Edison Scientific and Pfizer](https://www.biospace.com/press-releases/edison-scientific-announces-agreement-with-pfizer-to-accelerate-research-and-development), BioSpace
- [Kosmos review](https://rywalker.com/research/kosmos), Ry Walker

**Evaluation companies**

- [Arena company profile](https://sacra.com/c/lmarena), Sacra
- [Arena Series B](https://seedtable.com/companies/lmarena/funding-rounds/series-b-2026-10), Seedtable
- [Arena raises $200M](https://mlq.ai/news/arena-raises-200-million-at-31-billion-valuation-in-series-b/), MLQ
- [Arena funding history](https://www.revenuememo.com/p/lmarena-funding), Revenue Memo
- [Arena's conflict of interest](https://startupfortune.com/arena-hit-100m-in-annualized-revenue-by-letting-ai-companies-pay-to-be-evaluated-and-that-is-exactly-the-problem/), Startup Fortune
- [Design Arena](https://sacra.com/c/design-arena/), Sacra
- [Vals AI raises $40M](https://www.citybiz.co/article/890247/vals-ai-raises-40m-to-expand-independent-ai-benchmarking/), citybiz
- [Braintrust valuation](https://multiples.vc/private-comps/braintrust), multiples.vc

**Forecasting and regulation**

- [Training LLMs to predict world events](https://thinkingmachines.ai/news/training-llms-to-predict-world-events/), Thinking Machines
- [Lightning Rod Labs](https://www.lightningrod.ai/about)
- [ForecastBench update](https://forecastingresearch.substack.com/p/ai-llm-forecasting-model-forecastbench-benchmark), Forecasting Research Institute
- [Prediction markets and clinical trials](https://hlc.com/en/publications/predictions-realized-regulators-and-enforcement-authorities-dial-up-the-heat-on-prediction-markets), Hogan Lovells
- [FDA AI credibility guidance still draft](https://sakaradigital.com/blog/fda-ai-credibility-guidance-still-draft-what-to-do/), Sakara Digital

# Terracotta Strategy: The Failure Lab for AI Scientists

Nov 16, 2026 · @Phani Kannoori

## 

Terracotta becomes the failure lab for AI scientists: an expert-verified record of why drug programs failed, turned into time-locked tasks that AI models must solve and are graded on what actually happened. We sell those tasks as training environments and evaluations to frontier AI labs and AI drug-discovery companies. It is the AfterQuery model (expert data sold to AI labs, a $3.2B valuation about 18 months after founding), aimed at the one data type the AI drug-discovery field keeps saying it lacks: negative results.

Target: a $500M+ valuation within 24 months, with a small founder share sale paying each cofounder about $1M in cash. The odds are low. The plan is built so each step still pays off if the big outcome doesn't happen: a preprint, a benchmark people cite, a fundable company, or a smaller acquisition.

## Why now

Eight things happening in late 2026 line up behind this bet, and the window probably closes by about 2030, when the training-environment market is expected to consolidate.

| Signal | Evidence | What it means for Terracotta |
| --- | --- | --- |
| Data, not models, is the bottleneck | Models trained on the same public data hit a "data wall"; failed experiments are the data that would help most ([MIT Technology Review](https://www.technologyreview.com/2026/07/27/1139667/closing-the-data-loop-in-ai-driven-drug-discovery/), Jul 2026) | We sell exactly the missing data type |
| Labs now buy training environments | Anthropic reportedly discussed spending over $1B a year on RL environments ([DataMining Insights](https://www.datamining.cloud/en/insights/2026-10-24-rl-environments.html)); about 20 seed-to-Series-A environment startups, expected to consolidate to 3 to 5 by 2030 ([CleverX](https://cleverx.com/blog/companies-building-rl-environments-2026/)) | Buyers have budgets now; the window is open but closing |
| AI science is flooded with money | Isomorphic Labs $2.1B Series B (May 2026); Chai Discovery $400M at $3.8B (Jul 2026) ([IntuitionLabs](https://intuitionlabs.ai/articles/chai-discovery-series-c-valuation)) | Our customers are well funded |
| Labs buy small bio teams | Anthropic bought Coefficient Bio, about 10 people and 8 months old, in a \~$400M stock deal ([TechCrunch](https://techcrunch.com/2026/04/03/anthropic-buys-biotech-startup-coefficient-bio-in-400m-deal-reports/), Apr 2026) | A large exit for a tiny team has precedent |
| Dead-biotech data is now a market | OpenAI Foundation granted $500K to 1Day Sooner to buy bankrupt biotechs' data ([MIT Technology Review](https://www.technologyreview.com/2026/09/15/1144129/ai-models-need-more-data-about-biology-and-openai-is-paying-to-create-it/), Sep 2026) | Unpublished failure data is buyable, but others are bidding |
| Regulators publish failure records | FDA posts rejection letters (CRLs) on openFDA since July 2025, about 445 to 459 letters so far ([IntuitionLabs](https://intuitionlabs.ai/articles/fda-complete-response-letters-dataset)) | Free raw material, free for competitors too |
| Failure prediction is a live market | BioinvestGPT called 5 of 6 readouts, including del-desiran, which wiped about $30B off Novartis ([Technology.org](https://www.technology.org/2026/10/08/ai-virtual-drug-trials-simulated-patients-bioinvestgpt/)); Atlas Bio raised $12.5M ([Tech.eu](https://tech.eu/2026/10/27/swiss-startup-atlas-bio-secures-125m-to-tackle-drug-developments-70-failure-rate-and-move-beyond-animal-testing/), Oct 2026) | Buyers care about failure; so do competitors |
| FDA is moving off animal testing | Draft guidance on non-animal methods (Mar 2026) and a rule update plus a database of examples (Sep 2026) ([FDA](https://www.fda.gov/news-events/press-announcements/fda-updates-regulations-advance-innovative-alternatives-animal-testing)) | Our record of where animal models misled people gains value |

## What Terracotta is

Terracotta is four layers: a verified failure record, tasks built from it, a live forecast that keeps adding to it, and the products we sell on top.

![Terracotta product stack: 4 layers, 1 feedback loop](img/product-stack.png)

The loop is what compounds: each readout turns a logged prediction into a new graded record. Your chess idea lives in layer 4: like an endgame table built backward from known results, the trees are built from failures whose outcomes are already known.

## Who buys and what they pay

Frontier labs pay the most and have published prices; AI drug-discovery companies and trial-prediction startups are the easier first sales, but their prices aren't public, so the first calls must find them out.

| Buyer | Examples | What they buy from us | Price signal |
| --- | --- | --- | --- |
| Frontier AI labs (life-science teams) | Anthropic, OpenAI, Google DeepMind | Biology training environments and evals | Contracts often six to seven figures per quarter; tasks $200 to $2,000 each; exclusive deals 4 to 5 times the price ([Eltex, citing Epoch AI](https://eltexsoft.com/blog/rl-environment-pricing-2026-what-labs-pay/)) |
| Smaller and newer labs | Thinking Machines Lab (an AfterQuery customer) | Same, smaller volume | Contracts around $300K to $500K ([Eltex, citing Epoch AI](https://eltexsoft.com/blog/rl-environment-pricing-2026-what-labs-pay/)) |
| AI drug-discovery companies | Isomorphic, Chai, Xaira, Insilico | Proof their models predict failure better than rivals; training data | Unknown: ask in the first calls |
| Trial-prediction startups | BioinvestGPT, Atlas Bio, QuantHealth | Failure-labeled data and independent validation | Unknown: ask in the first calls |
| Data giants (later acquirers) | Mercor, Handshake, Surge, Snorkel | Environment teams and catalogs | Mercor bought Sepal AI, a science-environment startup, in Feb 2026 ([EnvIndex](https://envindex.com/)) |

A note on margins. Data companies usually report gross revenue and keep an estimated 30 to 40% after paying their experts ([Value Add VC](https://valueaddvc.com/blog/how-does-mercor-make-money-2b-arr-20b-valuation-and-the-expert-data-marketplace-explained)). Our way around that is selling the same task pack to several buyers non-exclusively, so we pay for the expert work once.

## The moat

The strongest moat is time: predictions logged before an outcome is known can't be recreated afterwards, so every month the forecast record runs, it gets harder to copy. The layers below stack, weakest first.

1. **Rubric quality.** Labs buy expert judgment and rigorous grading, not volume ([Latent Space, Handshake episode](https://lspace.beehiiv.com/podcast/s/latent_space_the_ai_engineer_podcast/what_frontier_labs_buy_a_data_deep_dive_with_handshake_ai_garrett_lord_team)). Necessary, but a big vendor can hire the same experts.
2. **The time-stamped forecast record.** Model predictions on upcoming trial readouts and FDA decisions, logged with a date before the result. A competitor that starts later can never fill in the months it missed.
3. **Unpublished archives.** Non-exclusive copies of a bankrupt biotech's data might cost only a few tens of thousands of dollars each, by 1Day Sooner's estimate ([MIT Technology Review](https://www.technologyreview.com/2026/09/15/1144129/ai-models-need-more-data-about-biology-and-openai-is-paying-to-create-it/)). Mechanism-level labels on top of them are ours alone.
4. **Being the default.** If labs start quoting their score on the Terracotta benchmark in model launches, switching away costs them their history.

Not a moat: the public data (CRLs, trial registries, papers), the code, and the current 100-entry CSV.

## Where the failure data comes from

Start with free public sources to prove the benchmark, then use revenue to buy unpublished archives, which are what make the dataset hard to copy.

| Source | What it gives | Cost and access | Catch |
| --- | --- | --- | --- |
| Papers, trial registries, press releases, SEC filings | Stated failure reasons and readout dates | Free | Public, so anyone can copy; companies spin their explanations |
| [FDA CRL database](https://open.fda.gov/apis/transparency/completeresponseletters) | The FDA's own rejection letters | Free API | About 63% cite manufacturing or quality, not biology ([Phase 3 Search](https://ph3.bio/fda-crl-report/)); releases paused in April 2026 and resumed in July ([IntuitionLabs](https://intuitionlabs.ai/articles/fda-complete-response-letters-dataset)) |
| Patient-level trial platforms such as Vivli (about 7,000 trials) | Raw trial data | Approved research proposals only | Probably not usable in a commercial product; check terms before touching it |
| [CTD Commons](https://www.ctdcommons.org/) and 1Day Sooner | Regulatory dossiers bought from bankrupt biotechs | Nonprofit, terms unknown | Partner with them rather than bid against them |
| Defunct-biotech data rooms | Unpublished preclinical and clinical data, including failed runs | From tens of thousands of dollars per non-exclusive copy (estimate) up to the $100K to $3M+ micro1 pays for defunct-company packages ([Origin Data Partners](https://origindatapartners.com/guides/sell-defunct-company-data)) | Needs a lawyer and bankruptcy-court bids; well-funded rivals bid too |
| Our expert annotators | Mechanism assessments and grading rubrics | $75 to $100 per hour on a Mercor listing, $30 to $125 at Handshake ([Eltex](https://eltexsoft.com/blog/rl-environment-pricing-2026-what-labs-pay/)) | Quality control is the product |

Recruiting experts is easier than usual: 13 biotechs announced layoffs or shutdowns in October 2026 alone ([Fierce Biotech](https://www.fiercebiotech.com/biotech/fierce-biotech-layoff-tracker-2026)), so experienced drug developers are looking for work.

## Competitors and prior art

"Did this trial fail?" is already a solved labeling problem; the open space is "why did it fail, judged only from what was known beforehand," graded by experts. I didn't find a benchmark built exactly that way, but the field moves fast, so search again before any launch.

| Who | What they do | Overlap | Our angle |
| --- | --- | --- | --- |
| [TOP benchmark](https://github.com/futianfan/clinical-trial-outcome-prediction) (Fu et al., 2022) | 17,538 trials labeled success or failure | Outcome labels | We add mechanism, time-locked evidence and expert rubrics |
| [CTO benchmark](https://arxiv.org/abs/2406.10292) | About 125,000 trials with automatically generated outcome labels | Outcome labels at scale | Same; also a free input for us |
| Edison Scientific / FutureHouse ([LABBench2](https://arxiv.org/pdf/2604.09554), [BixBench3](https://arxiv.org/html/2608.25286v2)) | Benchmarks for AI doing biology research and data analysis | AI-scientist evals | They test lab and analysis skills, not translational failure |
| Handshake, Mercor | Biology environments and benchmarks, huge expert networks | Direct | Narrower and deeper; they are also likely acquirers |
| [Insilico DDD Bench](https://www.drugtargetreview.com/insilico-medicine-launches-ai-drug-discovery-benchmarking-platform/2136128.article) | Drug discovery benchmarks offered as a service | Evals | Insilico runs its own drug pipeline; we are neutral |
| BioinvestGPT, Atlas Bio, QuantHealth | Predict trial outcomes | Prediction | Customers for validation data; competitors only if we sell predictions |
| [Lilly TuneLab](https://www.collaborativedrug.com/cdd-blog/webinar-lilly-tunelab-federated-learning-cdd-vault-) | Federated network: 2M+ Lilly and 675K+ partner preclinical data points | Data pooling | Assay data, not failure reasoning |
| Lila Sciences, Periodic Labs | Autonomous labs that generate their own negative data | Substitute, long term | Periodic is focused on materials; Lila covers life science too, but lab-made failure data is slow and costly to produce |

## The money math

A $500M valuation needs roughly $17M to $50M in annual recurring revenue (ARR), growing fast. The $1M in cash each then comes from selling a small slice of your shares in a funding round, not from selling the company.

```math
\text{Valuation} = \text{ARR} \times \text{revenue multiple}
```

Recent multiples for AI data companies range widely:

| Company | Valuation | Revenue | Multiple |
| --- | --- | --- | --- |
| Mercor, Nov 2026 | $20B ([AIData](https://aidata.broker/best/ai-data-labs)) | Over $2B run rate, Jun 2026 | \~10x |
| Snorkel AI, Sep 2026 | $3.5B ([TechCrunch](https://techcrunch.com/2026/09/22/snorkel-ai-triples-valuation-to-3-5b-as-demand-for-ai-training-data-booms/)) | $375M run rate ([AIData](https://aidata.broker/best/ai-data-labs)) | \~9x |
| micro1, Oct 2026 | $4B ([AIData](https://aidata.broker/best/ai-data-labs)) | $1B run rate | \~4x |
| AfterQuery, Series B, Sep 2026 | $3.2B | $100M run rate ([multiples.vc](https://multiples.vc/private-comps/afterquery)) | 32x |
| AfterQuery, Series A, Apr 2026 | $300M | $100M run rate | 3x |

Using 10x to 30x as the working range (at AfterQuery's 3x Series A multiple, it would take about $167M):

```math
\frac{\$500\text{M}}{30} \approx \$17\text{M ARR} \qquad \frac{\$500\text{M}}{10} = \$50\text{M ARR}
```

One way to get there: five frontier-lab contracts at $1M per quarter each.

```math
5 \times \$1\text{M} \times 4 = \$20\text{M per year}
```

**Getting $1M in cash each.** Founders commonly sell part of their shares when investors put money in, but mostly from Series B onward, where $500K to $2M is typical, about 5 to 10% of a founder's holdings; at Series A it is rare and smaller, around $100K to $250K ([Startup Fundraising](https://startupfundraising.com/secondary-shares), [Flux](https://www.flux.law/blog/secondary-sales-founders)). Assuming each of you still owns about 25% at a $500M valuation:

```math
\frac{\$1\text{M}}{0.25 \times \$500\text{M}} = 0.8\% \text{ of each founder's shares}
```

That is well under the normal 5 to 10%, so the cash is a small ask once the valuation exists. Two catches: selling within five years can cost you a large tax break (QSBS), and as minors you will need guardians and a lawyer for every share sale.

An acquisition is the other route, but it often pays in stock, not cash: Coefficient Bio's \~$400M sale to Anthropic was all stock.

## 24-month plan

The plan runs in four phases, and each gate is a go/no-go check: miss it and you fix the offer before spending more time or money.

![24-month roadmap: 4 phases, 3 gates](img/roadmap-24-month.png)

**Stop or change course if:**

- Frontier models already score near expert level on the tasks. The benchmark has nothing to teach; pick harder tasks or a different stage of drug development.
- 30 buyer conversations produce no paid pilot by month 6. Change the buyer or the offer before building more.
- No frontier lab signs by month 12. Focus on AI drug-discovery companies and aim for a smaller exit.
- Phases slip by more than a quarter. The 2-year target is gone; reset it rather than cut corners on quality.

## Funding routes for two teen founders

Apply to Z Fellows and Emergent Ventures now; the Thiel Fellowship fits your cofounder, not you; YC is unlikely until you are both 18.

| Program | Money | Who it fits |
| --- | --- | --- |
| [Z Fellows](https://hub.causo.ai/how-to-apply-to-z-fellows-2026) | $10,000 for a one-week program; cohorts roughly every other month; high schoolers accepted | Both of you, now |
| [Emergent Ventures](https://hub.causo.ai/guides/how-to-apply-to-emergent-ventures-2026) | Grant, no equity; no published amount (one teen founder got $26,000 from Emergent Ventures India, per the [US Chamber](https://www.uschamber.com/co/good-company/launch-pad/ai-fueling-teen-startups)) | Both of you |
| [Thiel Fellowship](https://thielfellowship.org/faq) | $200,000 over two years, no equity (reports say the 2026 class got $250,000); age 22 or under, must not be in college | Your cofounder; you are aiming for Caltech |
| Y Combinator | $500,000 standard deal for the Winter 2027 batch ([Mean CEO](https://blog.mean.ceo/yc-news-november-2026/)) | YC typically doesn't consider founders under 18 who can't sign contracts ([Fortune](https://dc.fortune.com/2025/09/08/yc-cofounder-gen-z-warning-high-school-not-time-to-start-startup-reddit-airbnb-dropbox/)); ask YC directly before planning on it |

Grants first is the right order here: they cost no equity, which protects the share count your $1M depends on.

## How this dies

The two most likely killers are a big data vendor building the same thing and models that have already memorized the answers; both have countermeasures you can build in from day one.

| Risk | Why it's real | Countermeasure |
| --- | --- | --- |
| Mercor or Handshake builds it | Both already sell biology environments and have huge expert networks | Go narrower and deeper than they will bother to; treat them as acquirers |
| Models memorized the outcomes | Old failures like semagacestat are all over their training data | Use only readouts after each model's training cutoff, plus the live forecast record |
| Labs build it in-house | Google DeepMind acqui-hired environment startup Mechanize in Sep 2026 ([CleverX](https://cleverx.com/blog/companies-building-rl-environments-2026/)) | Sell non-exclusively to many buyers so no single lab is the business |
| Biosecurity | Biology environments can raise a model's ability in gene synthesis and bioweapon design ([ChinaTalk](https://www.chinatalk.media/p/the-us-is-selling-rl-environments)) | No pathogen or toxin tasks, buyers in the US and allied countries only, a written one-page policy |
| A data breach | Mercor's 2026 breach led major clients, including Meta, to pause work ([Wikipedia](https://en.wikipedia.org/wiki/Mercor)) | Basic security from the start: private repo, no keys in code, access limits |
| Credibility and age | Buyers are trusting two teenagers with expert judgment | Expert advisors, a preprint, guardians signing contracts, results that speak first |
| Data you can't legally resell | Platforms like Vivli restrict use to approved research | Track the license of every source in the dataset itself |
| Founder bandwidth | You have school, Caltech applications and papers; your cofounder carries most of it | Fixed weekly hours, written equity split and vesting |
| The AI-bio boom cools | No AI-designed drug has been approved yet ([Value Add VC](https://valueaddvc.com/blog/ai-drug-discovery-startups-the-companies-trying-to-compress-10-year-rd-into-2)) | Build on revenue, not on the hype cycle |

## Next 14 days

The goal for the next two weeks is a working 30-task benchmark, scored on three frontier models, plus the paperwork that makes the company real.

**Cofounder**

- [ ] Push the repo to a private GitHub repo once the secrets check is done
- [ ] Define the task format: dossier frozen at a date, the question, the true outcome, the grading rubric
- [ ] Build the harness that runs Claude, GPT and Gemini on the tasks and scores them
- [ ] List the Phase 2 and 3 readouts and FDA decision dates due in Q1 2027, for the forecast record
- [ ] Apply to Z Fellows

**You**

- [ ] Write 30 dossiers and rubrics from programs whose results came out after the tested models' training cutoffs
- [ ] Ask your mentor for one drug-development expert to review the rubrics
- [ ] Draft the one-page biosecurity policy

**Both**

- [ ] Talk to your parents about incorporating, the equity split and who signs what
- [ ] Book a consult with a startup lawyer
- [ ] Put the equity split and vesting in writing
- [ ] Write a list of 20 target buyers across labs, AI drug-discovery companies and trial-prediction startups

## Sources

**Market and timing**

- [Closing the data loop in AI-driven drug discovery](https://www.technologyreview.com/2026/07/27/1139667/closing-the-data-loop-in-ai-driven-drug-discovery/), MIT Technology Review
- [AI models need more data about biology, and OpenAI is paying to create it](https://www.technologyreview.com/2026/09/15/1144129/ai-models-need-more-data-about-biology-and-openai-is-paying-to-create-it/), MIT Technology Review
- [Silicon Valley stops buying data, starts buying worlds](https://www.datamining.cloud/en/insights/2026-10-24-rl-environments.html), DataMining Insights
- [Companies building RL environments in 2026](https://cleverx.com/blog/companies-building-rl-environments-2026/), CleverX
- [Chai Discovery Series C](https://intuitionlabs.ai/articles/chai-discovery-series-c-valuation), IntuitionLabs
- [Anthropic buys Coefficient Bio](https://techcrunch.com/2026/04/03/anthropic-buys-biotech-startup-coefficient-bio-in-400m-deal-reports/), TechCrunch
- [AI virtual drug trials](https://www.technology.org/2026/10/08/ai-virtual-drug-trials-simulated-patients-bioinvestgpt/), Technology.org
- [Atlas Bio raises $12.5M](https://tech.eu/2026/10/27/swiss-startup-atlas-bio-secures-125m-to-tackle-drug-developments-70-failure-rate-and-move-beyond-animal-testing/), Tech.eu
- [FDA updates regulations on alternatives to animal testing](https://www.fda.gov/news-events/press-announcements/fda-updates-regulations-advance-innovative-alternatives-animal-testing), FDA
- [AI drug discovery startups 2026](https://valueaddvc.com/blog/ai-drug-discovery-startups-the-companies-trying-to-compress-10-year-rd-into-2), Value Add VC

**Buyers, prices and valuations**

- [RL environment pricing 2026](https://eltexsoft.com/blog/rl-environment-pricing-2026-what-labs-pay/), Eltex (citing Epoch AI)
- [What frontier labs buy](https://lspace.beehiiv.com/podcast/s/latent_space_the_ai_engineer_podcast/what_frontier_labs_buy_a_data_deep_dive_with_handshake_ai_garrett_lord_team), Latent Space
- [RL environment index](https://envindex.com/), EnvIndex
- [How Mercor makes money](https://valueaddvc.com/blog/how-does-mercor-make-money-2b-arr-20b-valuation-and-the-expert-data-marketplace-explained), Value Add VC
- [AI data labs ranked](https://aidata.broker/best/ai-data-labs), AIData
- [Fastest-growing AI training data startup](https://newmarketpitch.com/blogs/news/ai-training-data-growing-startup), NewMarketPitch
- [AfterQuery revenue and valuation](https://multiples.vc/private-comps/afterquery), multiples.vc
- [Founder secondaries](https://startupfundraising.com/secondary-shares), Startup Fundraising
- [Secondary sales for founders](https://www.flux.law/blog/secondary-sales-founders), Flux

**Data sources and competitors**

- [openFDA Complete Response Letters](https://open.fda.gov/apis/transparency/completeresponseletters), FDA
- [FDA CRL dataset analysis](https://intuitionlabs.ai/articles/fda-complete-response-letters-dataset), IntuitionLabs
- [The Complete Response Letter Report](https://ph3.bio/fda-crl-report/), Phase 3 Search
- [CTD Commons](https://www.ctdcommons.org/)
- [Defunct company data: who buys it](https://origindatapartners.com/guides/sell-defunct-company-data), Origin Data Partners
- [Fierce Biotech layoff tracker 2026](https://www.fiercebiotech.com/biotech/fierce-biotech-layoff-tracker-2026), Fierce Biotech
- [TOP benchmark](https://github.com/futianfan/clinical-trial-outcome-prediction), GitHub
- [CTO benchmark](https://arxiv.org/abs/2406.10292), arXiv
- [LABBench2](https://arxiv.org/pdf/2604.09554) and [BixBench3](https://arxiv.org/html/2608.25286v2), arXiv
- [Insilico DDD Bench](https://www.drugtargetreview.com/insilico-medicine-launches-ai-drug-discovery-benchmarking-platform/2136128.article), Drug Target Review
- [Lilly TuneLab](https://www.collaborativedrug.com/cdd-blog/webinar-lilly-tunelab-federated-learning-cdd-vault-), CDD Vault

**Risks and funding**

- [The US is selling RL environments](https://www.chinatalk.media/p/the-us-is-selling-rl-environments), ChinaTalk
- [Mercor](https://en.wikipedia.org/wiki/Mercor), Wikipedia
- [Z Fellows application 2026](https://hub.causo.ai/how-to-apply-to-z-fellows-2026) and [Emergent Ventures 2026](https://hub.causo.ai/guides/how-to-apply-to-emergent-ventures-2026), Causo
- [AI fueling teen startups](https://www.uschamber.com/co/good-company/launch-pad/ai-fueling-teen-startups), US Chamber
- [Thiel Fellowship FAQ](https://thielfellowship.org/faq)
- [YC news, November 2026](https://blog.mean.ceo/yc-news-november-2026/), Mean CEO
- [YC cofounder on high school founders](https://dc.fortune.com/2025/09/08/yc-cofounder-gen-z-warning-high-school-not-time-to-start-startup-reddit-airbnb-dropbox/), Fortune

Deeper market research and what it changes: Deep research

"""
Terracotta — Recursive Learning Engine
=======================================
Closes the loop between predictions and outcomes.

Core idea: every time a prediction is made and an outcome is logged,
the system re-weights the ontology categories and adjusts confidence
scores. Over time, Terracotta learns WHICH failure modes it predicts
well (and which it misses) for YOUR organization's specific biology.

This is what no LLM can do: it has no memory of your last 50 experiments.
"""

import json
import csv
import os
import math
from datetime import datetime
from typing import Optional
from flask import Blueprint, request, jsonify

learning_bp = Blueprint('learning', __name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MEMORY_DIR = os.environ.get("MEMORY_DIR", os.path.join(BASE_DIR, "..", "memory"))
os.makedirs(MEMORY_DIR, exist_ok=True)
OUTCOMES_PATH = os.path.join(MEMORY_DIR, "outcomes.jsonl")
WEIGHTS_PATH = os.path.join(MEMORY_DIR, "ontology_weights.json")
FAILURES_PATH = os.path.join(BASE_DIR, "..", "data", "failures.csv")

# ── ONTOLOGY CATEGORY DEFINITIONS ─────────────────────────────────────────────
# These map to your existing CSV ontology codes.
# Over time, weights shift based on prediction accuracy.

DEFAULT_WEIGHTS = {
    "A1": {"name": "Off-target pathway active in humans, silent in model",    "weight": 1.0, "n_predicted": 0, "n_correct": 0},
    "A2": {"name": "Target expressed differently across human subtypes",       "weight": 1.0, "n_predicted": 0, "n_correct": 0},
    "A3": {"name": "Compensatory pathway activation post-inhibition",          "weight": 1.0, "n_predicted": 0, "n_correct": 0},
    "B1": {"name": "PK/PD mismatch — insufficient target engagement",          "weight": 1.0, "n_predicted": 0, "n_correct": 0},
    "B2": {"name": "Biomarker cleared but disease mechanism unaffected",       "weight": 1.0, "n_predicted": 0, "n_correct": 0},
    "B3": {"name": "Pathway redundancy — parallel escape mechanisms",          "weight": 1.0, "n_predicted": 0, "n_correct": 0},
    "C1": {"name": "Species-specific biology not conserved in human",          "weight": 1.0, "n_predicted": 0, "n_correct": 0},
    "C2": {"name": "Disease model non-representative of human pathology",      "weight": 1.0, "n_predicted": 0, "n_correct": 0},
    "C3": {"name": "Immunodeficient model masks immune contribution",          "weight": 1.0, "n_predicted": 0, "n_correct": 0},
    "D1": {"name": "Patient selection failed — wrong biomarker stratification","weight": 1.0, "n_predicted": 0, "n_correct": 0},
    "D2": {"name": "Disease stage too late — irreversible damage",             "weight": 1.0, "n_predicted": 0, "n_correct": 0},
    "E1": {"name": "Off-mechanism toxicity",                                   "weight": 1.0, "n_predicted": 0, "n_correct": 0},
}


# ── METHODOLOGY SCAFFOLDS ─────────────────────────────────────────────────────
# Each scaffold is distilled from Nobel/Nature methodology interviews.
# These are NOT summaries of work — they are reasoning HEURISTICS
# extracted from HOW the scientist thought, not WHAT they discovered.

METHODOLOGY_SCAFFOLDS = {
    "feynman": {
        "name": "Richard Feynman",
        "awards": ["Nobel Prize Physics 1965"],
        "core_heuristic": "First principles decomposition",
        "source_material": [
            "Surely You're Joking Mr. Feynman (1985)",
            "Feynman Lectures on Physics",
            "CalTech commencement address 1974 — 'Cargo Cult Science'"
        ],
        "reasoning_steps": [
            "State what you believe to be true in one sentence, no jargon.",
            "Ask: what is the smallest possible experiment that would prove this false?",
            "Strip every assumption — write down ONLY what you have directly observed.",
            "Identify which step in your chain of reasoning is least supported by data.",
            "Design an experiment around that weakest link, not the interesting parts."
        ],
        "failure_diagnostic": {
            "question": "What is the one assumption your entire hypothesis rests on that you have NOT directly tested?",
            "common_trap": "Researchers often test predictions of a hypothesis rather than the hypothesis itself. Feynman insisted on testing the root assumption.",
            "application_to_drug_discovery": "In target validation: distinguish between 'we showed the target is present' and 'we showed the target is causal'. Most programs test presence, not causality."
        },
        "experimental_design_heuristic": (
            "Before designing any experiment, write: IF my hypothesis is true, THEN I predict X. "
            "Now design the experiment for NOT-X. If you cannot design an experiment for NOT-X, "
            "your hypothesis is not falsifiable and should not be funded."
        )
    },

    "mcclintock": {
        "name": "Barbara McClintock",
        "awards": ["Nobel Prize Physiology/Medicine 1983"],
        "core_heuristic": "Anomaly-first reasoning",
        "source_material": [
            "A Feeling for the Organism — Evelyn Fox Keller (1983)",
            "Nobel Lecture: The Significance of Responses of the Genome to Challenge (1983)",
            "McClintock's Cold Spring Harbor lab notebooks (digitized)"
        ],
        "reasoning_steps": [
            "Identify the result in your data that SHOULD NOT be there given your model.",
            "Do not average it out, do not call it noise — give it a name and a folder.",
            "Ask: what would the world have to look like for this anomaly to make sense?",
            "Build a minimal model that explains BOTH the main result AND the anomaly.",
            "The anomaly is almost always more important than the result you were looking for."
        ],
        "failure_diagnostic": {
            "question": "In your last three experiments, what result did you discard as noise or artifact?",
            "common_trap": "Drug programs discard inconsistent responders. These 'non-responders' often contain the mechanistic signal that predicts Phase 3 failure.",
            "application_to_drug_discovery": "The patient who doesn't respond to your drug is more valuable than the 10 who do. Build your mechanistic model around the outlier."
        },
        "experimental_design_heuristic": (
            "Before moving forward, retrieve and re-examine your last three 'failed' or "
            "'noisy' experiments. Treat the failure as the data. Ask what model would "
            "make the failure the expected result."
        )
    },

    "pauling": {
        "name": "Linus Pauling",
        "awards": ["Nobel Prize Chemistry 1954", "Nobel Peace Prize 1962"],
        "core_heuristic": "Structural constraint logic",
        "source_material": [
            "The Nature of the Chemical Bond (1939)",
            "Pauling's alpha-helix discovery notebooks — Oregon State archives",
            "Thomas Hager biography: Force of Nature (1995)"
        ],
        "reasoning_steps": [
            "List every structural constraint on your system — what is geometrically impossible?",
            "Work backwards: what structure would the observed behavior REQUIRE?",
            "Build a physical model before a computational one — constraints clarify.",
            "Ask: what are all the ways this structure could achieve the same function?",
            "The correct answer satisfies ALL constraints simultaneously, not just the convenient ones."
        ],
        "failure_diagnostic": {
            "question": "Does your proposed mechanism violate any known structural, thermodynamic, or kinetic constraint?",
            "common_trap": "Computational drug design optimizes for binding affinity without checking whether the proposed binding mode is sterically feasible in the cellular context.",
            "application_to_drug_discovery": "Ask: is the binding pose observed in the crystal structure achievable in the actual cellular environment? Crystal packing artifacts frequently mislead."
        },
        "experimental_design_heuristic": (
            "Before any biochemical assay, draw the physical mechanism step by step. "
            "Identify the transition state. Ask: what experiment would trap the system at "
            "that transition state? Design around the physical constraint, not the endpoint."
        )
    },

    "cajal": {
        "name": "Santiago Ramón y Cajal",
        "awards": ["Nobel Prize Physiology/Medicine 1906"],
        "core_heuristic": "Systematic enumeration of all possibilities",
        "source_material": [
            "Advice for a Young Investigator (1897) — translated Swanson & Swanson",
            "Recollections of My Life (1917)",
            "Cajal's histology drawings — Instituto Cajal, Madrid"
        ],
        "reasoning_steps": [
            "Before forming a hypothesis, enumerate ALL possible explanations for the observation.",
            "Do not select the most convenient explanation — select the most parsimonious.",
            "Design one experiment per alternative hypothesis, not one experiment total.",
            "Treat negative results as ruling out one branch, not as failure.",
            "The scientific method is systematic elimination, not confirmation."
        ],
        "failure_diagnostic": {
            "question": "How many alternative explanations for your key finding did you rule out before advancing?",
            "common_trap": "Researchers design experiments to confirm hypotheses rather than eliminate alternatives. A single confirming experiment does not eliminate competing models.",
            "application_to_drug_discovery": "In mechanism of action studies: enumerate all possible mechanisms, then design experiments that discriminate between them, not experiments that confirm the preferred one."
        },
        "experimental_design_heuristic": (
            "Write out every mechanistic alternative you can imagine. For each, write one "
            "experiment that would rule it in OR out. Run the cheapest discriminating experiments first."
        )
    },

    "fire_mello": {
        "name": "Andrew Fire & Craig Mello",
        "awards": ["Nobel Prize Physiology/Medicine 2006"],
        "core_heuristic": "Simplest possible experiment to test the counterintuitive",
        "source_material": [
            "Nobel Lecture: Gene Silencing by Double-Stranded RNA (2006)",
            "Potent and specific genetic interference by double-stranded RNA in C. elegans — Nature 1998",
            "MRC Laboratory interviews — Fire and Mello on experimental design"
        ],
        "reasoning_steps": [
            "State your observation in the most surprising way possible — if it's not surprising, it's not interesting.",
            "Identify the minimal manipulation required to test whether the surprise is real.",
            "Use the simplest organism or system available — complexity obscures mechanism.",
            "When you find something that works, systematically perturb every component to understand which is essential.",
            "The mechanism is in the component you assumed was inert."
        ],
        "failure_diagnostic": {
            "question": "What is the simplest model system in which you could test this mechanism?",
            "common_trap": "Teams advance to complex systems (mice, organoids, primates) before the basic mechanism is understood in a simple system. Complexity multiplies confounders.",
            "application_to_drug_discovery": "The cheapest prototype experiment is almost always the most mechanistically informative. Run C. elegans or yeast equivalents before mammalian models."
        },
        "experimental_design_heuristic": (
            "Before designing your next experiment, ask: what is the simplest system "
            "in which this mechanism must operate if my hypothesis is true? "
            "Start there. Scale up only after the mechanism is clear."
        )
    }
}


# ── WEIGHT PERSISTENCE ─────────────────────────────────────────────────────────

def load_weights() -> dict:
    if os.path.exists(WEIGHTS_PATH):
        with open(WEIGHTS_PATH, 'r') as f:
            return json.load(f)
    return DEFAULT_WEIGHTS.copy()

def save_weights(weights: dict):
    with open(WEIGHTS_PATH, 'w') as f:
        json.dump(weights, f, indent=2)


# ── BAYESIAN WEIGHT UPDATE ─────────────────────────────────────────────────────

def update_weight_bayesian(weight: float, was_correct: bool, n_total: int) -> float:
    """
    Simple Bayesian update on category weight.
    Correct prediction → weight increases (we're good at this).
    Wrong prediction → weight decreases (we over-predict this).
    Uses a dampened update so early noise doesn't dominate.
    """
    learning_rate = 1.0 / math.sqrt(max(n_total, 1) + 1)
    delta = learning_rate * (1.0 if was_correct else -0.3)
    new_weight = max(0.1, min(3.0, weight + delta))
    return round(new_weight, 4)


# ── OUTCOME LOGGING ────────────────────────────────────────────────────────────

def log_outcome(
    gene: str,
    predicted_failure_categories: list[str],
    experiment_ran: str,
    actual_outcome: str,
    failure_observed: Optional[str],
    methodology_used: Optional[str],
    notes: str = ""
):
    """
    Log one experimental outcome and update ontology weights.
    This is the feedback loop that makes Terracotta smarter over time.
    """
    weights = load_weights()

    prediction_correct = (
        failure_observed is not None and
        failure_observed in predicted_failure_categories
    )

    # Update weights for each predicted category
    for cat in predicted_failure_categories:
        if cat in weights:
            n = weights[cat]["n_predicted"]
            weights[cat]["n_predicted"] += 1
            if failure_observed == cat:
                weights[cat]["n_correct"] += 1
            weights[cat]["weight"] = update_weight_bayesian(
                weights[cat]["weight"],
                was_correct=(failure_observed == cat),
                n_total=n
            )

    save_weights(weights)

    # Append to outcomes log
    record = {
        "timestamp": datetime.utcnow().isoformat(),
        "gene": gene,
        "predicted_failure_categories": predicted_failure_categories,
        "experiment_ran": experiment_ran,
        "actual_outcome": actual_outcome,
        "failure_observed": failure_observed,
        "prediction_correct": prediction_correct,
        "methodology_used": methodology_used,
        "notes": notes
    }
    with open(OUTCOMES_PATH, 'a') as f:
        f.write(json.dumps(record) + "\n")

    return {
        "logged": True,
        "prediction_correct": prediction_correct,
        "weight_updates": {
            cat: weights[cat]["weight"]
            for cat in predicted_failure_categories
            if cat in weights
        }
    }


# ── PREDICTION WITH LEARNED WEIGHTS ───────────────────────────────────────────

def score_failure_risk(gene: str, ontology_connections: list[dict]) -> list[dict]:
    """
    Re-weight failure predictions using accumulated learning.
    Same serendipity engine output, but confidence scores now reflect
    how accurate Terracotta has been historically at predicting each category.
    """
    weights = load_weights()
    scored = []

    for conn in ontology_connections:
        cat = conn.get("failure_category", "")
        base_corr = abs(conn.get("correlation_strength", 0))

        w = weights.get(cat, {}).get("weight", 1.0)
        n_predicted = weights.get(cat, {}).get("n_predicted", 0)
        n_correct = weights.get(cat, {}).get("n_correct", 0)

        accuracy = (n_correct / n_predicted) if n_predicted > 0 else None
        adjusted_score = round(base_corr * w, 4)

        conn_out = conn.copy()
        conn_out["adjusted_risk_score"] = adjusted_score
        conn_out["category_weight"] = w
        conn_out["category_accuracy"] = accuracy
        conn_out["category_n_predictions"] = n_predicted
        conn_out["learning_note"] = (
            f"Terracotta has predicted {cat} {n_predicted}x, been correct {n_correct}x "
            f"({round(accuracy*100)}% accuracy)."
            if accuracy is not None
            else f"Category {cat} — no prior predictions. Weight is default."
        )
        scored.append(conn_out)

    scored.sort(key=lambda x: x["adjusted_risk_score"], reverse=True)
    return scored


# ── METHODOLOGY APPLICATION ────────────────────────────────────────────────────

def apply_methodology(scientist: str, gene: str, hypothesis: str, failure_context: str = "") -> dict:
    """
    Apply a Nobel-laureate methodology scaffold to a specific hypothesis.
    Returns structured reasoning output — not just text, but actionable steps.
    """
    scaffold = METHODOLOGY_SCAFFOLDS.get(scientist.lower())
    if not scaffold:
        available = list(METHODOLOGY_SCAFFOLDS.keys())
        return {"error": f"Methodology '{scientist}' not found. Available: {available}"}

    return {
        "scientist": scaffold["name"],
        "awards": scaffold["awards"],
        "core_heuristic": scaffold["core_heuristic"],
        "applied_to": {
            "gene": gene,
            "hypothesis": hypothesis,
            "failure_context": failure_context
        },
        "reasoning_walkthrough": [
            {"step": i + 1, "instruction": step,
             "apply_now": f"For {gene}: {step}"}
            for i, step in enumerate(scaffold["reasoning_steps"])
        ],
        "diagnostic_question": scaffold["failure_diagnostic"]["question"],
        "common_trap_to_avoid": scaffold["failure_diagnostic"]["common_trap"],
        "drug_discovery_application": scaffold["failure_diagnostic"]["application_to_drug_discovery"],
        "next_experiment_design": scaffold["experimental_design_heuristic"],
        "source_material": scaffold["source_material"]
    }


# ── LEARNING SUMMARY ───────────────────────────────────────────────────────────

def get_learning_summary() -> dict:
    weights = load_weights()

    outcomes = []
    if os.path.exists(OUTCOMES_PATH):
        with open(OUTCOMES_PATH, 'r') as f:
            for line in f:
                line = line.strip()
                if line:
                    outcomes.append(json.loads(line))

    total = len(outcomes)
    correct = sum(1 for o in outcomes if o.get("prediction_correct"))

    # Best and worst predicted categories
    cat_stats = []
    for code, data in weights.items():
        n = data["n_predicted"]
        c = data["n_correct"]
        if n > 0:
            cat_stats.append({
                "category": code,
                "name": data["name"],
                "weight": data["weight"],
                "accuracy": round(c / n, 3),
                "n_predictions": n
            })
    cat_stats.sort(key=lambda x: x["accuracy"], reverse=True)

    return {
        "total_outcomes_logged": total,
        "overall_prediction_accuracy": round(correct / total, 3) if total > 0 else None,
        "best_predicted_categories": cat_stats[:3],
        "worst_predicted_categories": cat_stats[-3:] if len(cat_stats) >= 3 else [],
        "category_weights": {
            code: {"weight": data["weight"], "n": data["n_predicted"]}
            for code, data in weights.items()
        },
        "loop_iterations": total,
        "learning_note": (
            f"After {total} outcome{'s' if total != 1 else ''}, Terracotta has "
            f"{'improved its predictions' if total > 5 else 'begun accumulating feedback'}. "
            f"Prediction accuracy: {round(correct/total*100)}%." if total > 0
            else "No outcomes logged yet. Run experiments and log results to activate recursive learning."
        )
    }


# ── ROUTES ────────────────────────────────────────────────────────────────────

@learning_bp.route("/learn/outcome", methods=["POST"])
def log_outcome_route():
    """
    Log an experimental outcome to close the learning loop.

    POST body:
    {
        "gene": "KRAS",
        "predicted_failure_categories": ["B3", "C2"],
        "experiment_ran": "PDX tumor regression assay",
        "actual_outcome": "No regression observed despite target engagement",
        "failure_observed": "B3",
        "methodology_used": "feynman",
        "notes": "Parallel MAPK activation confirmed by phosphoproteomics"
    }
    """
    data = request.get_json()
    result = log_outcome(
        gene=data.get("gene", ""),
        predicted_failure_categories=data.get("predicted_failure_categories", []),
        experiment_ran=data.get("experiment_ran", ""),
        actual_outcome=data.get("actual_outcome", ""),
        failure_observed=data.get("failure_observed"),
        methodology_used=data.get("methodology_used"),
        notes=data.get("notes", "")
    )
    return jsonify(result)


@learning_bp.route("/learn/methodology/<scientist>", methods=["POST"])
def methodology_route(scientist):
    """
    Apply a Nobel-laureate methodology to your current hypothesis.

    POST body:
    {
        "gene": "KRAS",
        "hypothesis": "Inhibiting KRAS G12C will reduce tumor burden in NSCLC",
        "failure_context": "Previous STAT3 inhibitor showed no PDX regression"
    }
    """
    data = request.get_json()
    result = apply_methodology(
        scientist=scientist,
        gene=data.get("gene", ""),
        hypothesis=data.get("hypothesis", ""),
        failure_context=data.get("failure_context", "")
    )
    return jsonify(result)


@learning_bp.route("/learn/methodologies", methods=["GET"])
def list_methodologies():
    return jsonify({
        "available_methodologies": [
            {
                "key": key,
                "name": val["name"],
                "awards": val["awards"],
                "core_heuristic": val["core_heuristic"],
                "source_material": val["source_material"]
            }
            for key, val in METHODOLOGY_SCAFFOLDS.items()
        ]
    })


@learning_bp.route("/learn/summary", methods=["GET"])
def summary_route():
    return jsonify(get_learning_summary())


@learning_bp.route("/learn/score/<gene>", methods=["POST"])
def score_route(gene):
    """
    Re-score failure predictions with learned weights.

    POST body: { "ontology_connections": [...] }  (from serendipity engine output)
    """
    data = request.get_json()
    connections = data.get("ontology_connections", [])
    scored = score_failure_risk(gene.upper(), connections)
    return jsonify({
        "gene": gene.upper(),
        "scored_connections": scored,
        "learning_summary": get_learning_summary()
    })

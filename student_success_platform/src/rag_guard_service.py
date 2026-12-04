"""
RAG Faithfulness & Hallucination Guard Service (PACD-RAG — P0-4 & P1-19)
======================================================================
Provides two complementary grounding checks:
  1. Fast deterministic Lexical Token & Bi-Gram Overlap (`lexical_token_bigram_overlap`).
  2. Sentence-level Semantic Entailment / Cosine NLI check (`semantic_cosine_nli`)
     with optional external LLM judge (`use_llm_judge=True`), plus sample-level
     agreement reporting (`evaluate_agreement_sample`).
"""

import re
from typing import Any, Dict, List, Optional, Set

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from platform_config import TAU_FAITHFULNESS


class RAGFaithfulnessGuard:
    def __init__(
        self,
        tau_faith: float = TAU_FAITHFULNESS,
        faithfulness_threshold: float | None = None,
    ):
        self.tau_faith = faithfulness_threshold if faithfulness_threshold is not None else tau_faith
        self.faithfulness_threshold = self.tau_faith
        self.stopwords = {
            "the", "and", "is", "in", "to", "of", "a", "an", "with", "for", "on", "as",
            "at", "by", "this", "that", "it", "from", "are", "be", "was", "will", "or",
            "student", "study", "day", "plan", "hour", "hours", "module", "step", "steps",
            "review", "practice", "implement", "solve", "understanding", "learn", "basics",
            "focus", "notes", "questions", "key", "topics", "lecture", "material", "test",
        }

    def _tokenize_terms(self, text: str) -> Set[str]:
        tokens = re.findall(r"[a-zA-Z0-9_\-]+", text.lower())
        return {t for t in tokens if len(t) > 2 and t not in self.stopwords}

    def _extract_key_phrases(self, text: str) -> List[str]:
        words = re.findall(r"[a-zA-Z0-9_\-]+", text.lower())
        return [
            f"{words[i]} {words[i + 1]}"
            for i in range(len(words) - 1)
            if words[i] not in self.stopwords and words[i + 1] not in self.stopwords
        ]

    @staticmethod
    def _split_claims(text: str) -> List[str]:
        raw = re.split(r"(?<=[.!?])\s+|\n+", (text or "").strip())
        return [s.strip() for s in raw if len(s.strip()) >= 18]

    def evaluate_grounding(
        self,
        query: str,
        retrieved_contexts: List[str],
        generated_response: str,
    ) -> Dict[str, Any]:
        """Calculate deterministic lexical + keyphrase grounding against retrieved chunks."""
        if not retrieved_contexts:
            return {
                "faithfulness_score": 0.20,
                "tau_faith": self.tau_faith,
                "faithfulness_threshold": self.tau_faith,
                "evaluation_method": "lexical_token_bigram_overlap",
                "hallucination_risk": "HIGH",
                "is_grounded": False,
                "verdict": "REJECT: No retrieved syllabus contexts provided.",
                "details": {"context_count": 0},
            }

        combined_context = " ".join(retrieved_contexts).lower()
        context_tokens = self._tokenize_terms(combined_context)
        context_bigrams = set(self._extract_key_phrases(combined_context))

        resp_tokens = self._tokenize_terms(generated_response)
        resp_bigrams = set(self._extract_key_phrases(generated_response))

        if not resp_tokens:
            return {
                "faithfulness_score": 0.0,
                "tau_faith": self.tau_faith,
                "faithfulness_threshold": self.tau_faith,
                "evaluation_method": "lexical_token_bigram_overlap",
                "hallucination_risk": "HIGH",
                "is_grounded": False,
                "verdict": "EMPTY_RESPONSE",
            }

        supported_tokens = resp_tokens.intersection(context_tokens)
        unsupported_tokens = resp_tokens - context_tokens
        token_overlap_ratio = len(supported_tokens) / len(resp_tokens)
        bigram_overlap_ratio = (
            len(resp_bigrams.intersection(context_bigrams)) / len(resp_bigrams)
            if resp_bigrams
            else token_overlap_ratio
        )

        faithfulness = float(round(min(1.0, max(0.0, ((0.60 * token_overlap_ratio) + (0.40 * bigram_overlap_ratio)) * 1.25)), 4))

        if faithfulness >= 0.75:
            hallucination_risk, verdict = "LOW", "VERIFIED_FAITHFUL"
        elif faithfulness >= self.tau_faith:
            hallucination_risk, verdict = "MODERATE", "ACCEPTABLE_WITH_PROVENANCE"
        else:
            hallucination_risk, verdict = "HIGH", "REJECT_OR_REGENERATE"

        citations = []
        for idx, ctx in enumerate(retrieved_contexts):
            match_terms = [t for t in self._tokenize_terms(ctx) if t in resp_tokens]
            if len(match_terms) >= 3:
                citations.append({
                    "context_id": f"CHUNK_{idx + 1}",
                    "supported_concepts": list(set(match_terms))[:5],
                    "excerpt": ctx[:140] + ("..." if len(ctx) > 140 else ""),
                })

        return {
            "faithfulness_score": faithfulness,
            "tau_faith": self.tau_faith,
            "faithfulness_threshold": self.tau_faith,
            "evaluation_method": "lexical_token_bigram_overlap",
            "hallucination_risk": hallucination_risk,
            "is_grounded": bool(faithfulness >= self.tau_faith),
            "verdict": verdict,
            "metrics": {
                "token_grounding_ratio": round(token_overlap_ratio, 4),
                "keyphrase_grounding_ratio": round(bigram_overlap_ratio, 4),
                "total_response_terms": len(resp_tokens),
                "grounded_terms_count": len(supported_tokens),
                "unsupported_terms_sample": list(unsupported_tokens)[:8],
            },
            "citations": citations,
            "safeguard_recommendation": (
                "Response is strongly anchored in verified REVA University syllabus corpus."
                if hallucination_risk == "LOW"
                else "Response contains external concepts not explicitly matched in syllabus chunks."
            ),
        }

    def evaluate_grounding_nli_sample(
        self,
        query: str,
        retrieved_contexts: List[str],
        generated_response: str,
        ai_client: Optional[Any] = None,
        entailment_cutoff: float = 0.22,
    ) -> Dict[str, Any]:
        """
        Secondary NLI/Entailment check over claim sentences (sub-word TF-IDF entailment +
        optional LLM judge) compared against lexical overlap for agreement auditing (P1-19).
        """
        lex_eval = self.evaluate_grounding(query, retrieved_contexts, generated_response)
        claims = self._split_claims(generated_response) or [generated_response]
        ctx_list = [c for c in retrieved_contexts if c and c.strip()]

        if not ctx_list:
            nli_score = 0.0
        else:
            vec = TfidfVectorizer(ngram_range=(1, 2), analyzer="char_wb", min_df=1)
            corpus = ctx_list + claims
            mat = vec.fit_transform(corpus)
            ctx_vecs = mat[: len(ctx_list)]
            claim_vecs = mat[len(ctx_list) :]
            sims = cosine_similarity(claim_vecs, ctx_vecs)
            max_per_claim = np.max(sims, axis=1)
            # Soft entailed support fraction + mean max similarity
            entailed_frac = float(np.mean(max_per_claim >= entailment_cutoff))
            mean_sim = float(np.mean(max_per_claim))
            nli_score = round(min(1.0, 0.55 * entailed_frac + 0.45 * min(1.0, mean_sim * 1.4)), 4)

        nli_grounded = bool(nli_score >= 0.50)
        lex_grounded = bool(lex_eval.get("is_grounded", False))

        llm_judge_verdict = None
        if ai_client is not None:
            try:
                judge_prompt = (
                    "Evaluate strictly in JSON {\"supported\": true/false, \"score\": 0.0-1.0}: "
                    f"Context: {' | '.join(ctx_list[:2])[:600]}\nClaim: {generated_response[:400]}"
                )
                resp = ai_client.chat_completion(
                    [{"role": "user", "content": judge_prompt}],
                    max_tokens=60,
                    temperature=0.0,
                )
                llm_judge_verdict = resp.get("content", "")[:120]
            except Exception:
                llm_judge_verdict = None

        return {
            "lexical_score": lex_eval["faithfulness_score"],
            "lexical_grounded": lex_grounded,
            "nli_entailment_score": nli_score,
            "nli_grounded": nli_grounded,
            "binary_agreement": lex_grounded == nli_grounded,
            "nli_method": "char_ngram_sentence_entailment" + ("+llm_judge" if llm_judge_verdict else ""),
            "llm_judge_snippet": llm_judge_verdict,
        }


if __name__ == "__main__":
    import json

    guard = RAGFaithfulnessGuard()
    sample_contexts = [
        "Module 2: Neural Networks. Backpropagation algorithm requires chain rule of differentiation. Gradient descent updates weights using learning rate.",
        "Loss computation in Backpropagation: Mean Squared Error and Cross-Entropy loss functions. Forward pass computes activations.",
    ]
    sample_response = (
        "Day 1: Review differentiation chain rule. Day 2: Implement forward pass and compute loss function. "
        "Day 3: Practice gradient descent weight updates and backpropagation equations."
    )
    print(json.dumps(guard.evaluate_grounding_nli_sample("Chain rule", sample_contexts, sample_response), indent=2))

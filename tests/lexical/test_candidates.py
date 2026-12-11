import pytest

from codeplag.config import LexicalConfig
from codeplag.eval.synthetic import build_cohort
from codeplag.lexical import (
    ArchiveIndex,
    candidate_probability,
    choose_bands_rows,
    fingerprint_cohort,
    generate_candidates,
    lsh_threshold,
)


@pytest.fixture(scope="module")
def synthetic():
    return build_cohort(n_honest=100, n_plagiarised=40, seed=0)


def test_candidate_recall_and_reduction_on_synthetic_cohort(synthetic):
    """Objective O2: candidate recall >= 99 % while discarding most pairs (threshold only, no top-k)."""
    cohort, truth, _ = synthetic
    result = generate_candidates(cohort, LexicalConfig(candidate_top_k=0, candidate_top_k_per_submission=0))
    found = {(p.a, p.b) for p in result.candidates}
    recall = len(truth & found) / len(truth)
    assert recall >= 0.99, sorted(truth - found)
    assert result.reduction_ratio >= 0.95
    assert result.stats["n_pairs_total"] == 140 * 139 // 2



def test_candidate_floor_grows_with_cohort(synthetic):
    """Pairs below the score threshold are kept up to max(top_k, per_submission * n), whichever is larger."""
    cohort, _, _ = synthetic
    only_score = len(generate_candidates(cohort, LexicalConfig(candidate_top_k=0, candidate_top_k_per_submission=0)).candidates)
    fixed = len(generate_candidates(cohort, LexicalConfig(candidate_top_k=300, candidate_top_k_per_submission=0,
                                                          candidate_min_score=1.0)).candidates)
    scaled = len(generate_candidates(cohort, LexicalConfig(candidate_top_k=300, candidate_top_k_per_submission=5,
                                                           candidate_min_score=1.0)).candidates)
    assert fixed == 300
    assert scaled == 5 * 140  # 700 > 300
    assert only_score < scaled

def test_plagiarised_pairs_rank_at_the_top(synthetic):
    """All planted pairs rank within the top 1.25 x |truth| of 9,730 pairs.

    The slack exists because the standard library itself contains near-duplicate modules
    (bz2/lzma, chunk/wave, imghdr/sndhdr), which the lexical stage correctly ranks highly.
    """
    cohort, truth, _ = synthetic
    result = generate_candidates(cohort)
    top = {(p.a, p.b) for p in result.candidates[: int(len(truth) * 1.25)]}
    assert truth <= top, sorted(truth - top)


def test_partial_copy_detected_by_containment(synthetic):
    cohort, truth, kinds = synthetic
    result = generate_candidates(cohort)
    by_pair = {(p.a, p.b): p.features for p in result.candidates}
    for pair, kind in kinds.items():
        if kind != "partial_50":
            continue
        f = by_pair[pair]
        assert max(f["lex_containment_ab"], f["lex_containment_ba"]) > f["lex_jaccard_idf"]


def test_lsh_probability_helpers():
    assert lsh_threshold(32, 4) == pytest.approx((1 / 32) ** 0.25)
    assert candidate_probability(1.0, 32, 4) == 1.0
    assert candidate_probability(0.0, 32, 4) == 0.0
    b, r = choose_bands_rows(0.3, num_perm=128, target_recall=0.99)
    assert b * r == 128 and candidate_probability(0.3, b, r) >= 0.99
    with pytest.raises(ValueError):
        choose_bands_rows(0.01, num_perm=4, target_recall=0.999)


def test_archive_finds_copies_and_survives_save_load(synthetic, tmp_path):
    cohort, truth, kinds = synthetic
    cfg = LexicalConfig()
    fps = fingerprint_cohort(cohort, cfg)
    archive_ids = {sid for sid in fps if not sid.startswith("plag")}
    archive = ArchiveIndex(cfg.k, cfg.w, bands=64, rows=2)
    for sid in sorted(archive_ids):
        archive.add(sid, fps[sid])

    path = tmp_path / "archive.pkl"
    archive.save(path)
    loaded = ArchiveIndex.load(path)
    assert len(loaded) == len(archive_ids)

    hits = 0
    whole_copies = [(pair, kind) for pair, kind in kinds.items() if kind != "partial_50"]
    for (a, b), _kind in whole_copies:
        plag, orig = (a, b) if a.startswith("plag") else (b, a)
        matches = loaded.search(plag, fps[plag])
        if matches and matches[0].b == orig:
            hits += 1
    assert hits / len(whole_copies) >= 0.95
    # LSH must not return the whole archive for each query.
    assert len(loaded.query(fps[next(iter(archive_ids))])) < len(archive_ids) * 0.2

import random

from codeplag.lexical import fingerprint, kgram_hashes, token_id, winnow

K, W = 20, 6


def _random_tokens(rng, n, alphabet=200):
    return [f"t{rng.randrange(alphabet)}" for _ in range(n)]


def test_token_ids_are_stable():
    # Fixed value: archives saved on one machine must load on another.
    assert token_id("ID") == token_id("ID")
    assert token_id("ID") != token_id("NUM")
    # Pinned value: changing the hash would invalidate every saved archive index.
    assert token_id("ID") == 1668235096156738738


def test_rolling_hash_matches_direct_hash():
    rng = random.Random(0)
    kinds = _random_tokens(rng, 100)
    rolling = kgram_hashes(kinds, K)
    direct = kgram_hashes(kinds[37 : 37 + K], K)
    assert rolling[37] == direct[0]
    assert len(rolling) == 100 - K + 1


def test_winnowing_guarantee_shared_run_of_w_plus_k_minus_1():
    """Report: any shared run of length >= w + k - 1 produces at least one common fingerprint."""
    rng = random.Random(1)
    for _ in range(300):
        run = _random_tokens(rng, W + K - 1)
        a = _random_tokens(rng, rng.randrange(0, 80)) + run + _random_tokens(rng, rng.randrange(0, 80))
        b = _random_tokens(rng, rng.randrange(0, 80)) + run + _random_tokens(rng, rng.randrange(0, 80))
        assert fingerprint(a, K, W).hashes & fingerprint(b, K, W).hashes


def test_runs_shorter_than_k_never_match():
    rng = random.Random(2)
    for _ in range(100):
        run = _random_tokens(rng, K - 1, alphabet=10**6)
        a = _random_tokens(rng, 60, alphabet=10**6) + run + _random_tokens(rng, 60, alphabet=10**6)
        b = _random_tokens(rng, 60, alphabet=10**6) + run + _random_tokens(rng, 60, alphabet=10**6)
        assert not fingerprint(a, K, W).hashes & fingerprint(b, K, W).hashes


def test_rightmost_minimum_and_no_duplicate_positions():
    assert winnow([5, 1, 7, 1, 9], 3) == [(1, 1), (1, 3)]
    assert winnow([3, 2, 1, 4, 5, 6], 2) == [(2, 1), (1, 2), (4, 3), (5, 4)]


def test_short_documents_still_get_a_fingerprint():
    assert winnow([9, 4, 4], 6) == [(4, 2)]
    assert len(fingerprint(_random_tokens(random.Random(3), K + 2), K, W)) == 1
    assert len(fingerprint(_random_tokens(random.Random(3), K - 1), K, W)) == 0

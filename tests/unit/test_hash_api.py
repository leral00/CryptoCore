import hashlib
import io

import pytest

from cryptocore.hash import ALGORITHMS, CHUNK_SIZE, hash_stream, new_hasher

REFERENCE = {"sha256": hashlib.sha256, "sha3-256": hashlib.sha3_256}


@pytest.mark.parametrize("algorithm", sorted(REFERENCE))
def test_new_hasher_known_algorithms(algorithm):
    hasher = new_hasher(algorithm)
    hasher.update(b"abc")
    assert hasher.hexdigest() == REFERENCE[algorithm](b"abc").hexdigest()
    assert hasher.digest() == REFERENCE[algorithm](b"abc").digest()
    assert hasher.digest_size == 32


@pytest.mark.parametrize("name", ["md5", "sha1", "SHA256", "", "sha512"])
def test_new_hasher_unknown_algorithm(name):
    with pytest.raises(ValueError):
        new_hasher(name)


def test_registry_and_chunk_size():
    assert set(ALGORITHMS) == {"sha256", "sha3-256"}
    assert CHUNK_SIZE > 0


@pytest.mark.parametrize("algorithm", sorted(REFERENCE))
@pytest.mark.parametrize("size", [0, 1, 135, 136, 137, 64, 65, 100000])
def test_hash_stream_matches_reference(algorithm, size):
    data = bytes((i * 13) % 256 for i in range(size))

    for chunk in (1, 7, 64, 136, CHUNK_SIZE):
        result = hash_stream(new_hasher(algorithm), io.BytesIO(data), chunk_size=chunk)
        assert result == REFERENCE[algorithm](data).hexdigest()


@pytest.mark.parametrize("algorithm", sorted(REFERENCE))
def test_incremental_update_equals_single_update(algorithm):
    data = bytes(range(256)) * 5
    one = new_hasher(algorithm)
    one.update(data)
    many = new_hasher(algorithm)
    for i in range(0, len(data), 37):
        many.update(data[i:i + 37])

    assert one.digest() == many.digest()


@pytest.mark.parametrize("algorithm", sorted(REFERENCE))
def test_digest_does_not_change_state_and_copy_is_independent(algorithm):
    hasher = new_hasher(algorithm)
    hasher.update(b"part one")
    snapshot = hasher.copy()
    first = hasher.digest()

    assert hasher.digest() == first
    hasher.update(b" part two")
    assert snapshot.digest() == first
    assert hasher.digest() == REFERENCE[algorithm](b"part one part two").digest()


@pytest.mark.parametrize("algorithm", sorted(REFERENCE))
def test_update_rejects_non_bytes(algorithm):
    with pytest.raises(TypeError):
        new_hasher(algorithm).update("text")

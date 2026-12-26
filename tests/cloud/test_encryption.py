import base64

from custom_components.xiaomi_vacuum.cloud.encryption import (
    decrypt,
    encrypt_params,
    generate_nonce,
    sign_nonce,
)

SSECURITY = base64.b64encode(b"0123456789abcdef").decode()
NONCE = base64.b64encode(b"abcdefgh1234").decode()
URL = "https://de.api.io.mi.com/app/v2/home/x"


def test_the_fields_of_a_request_are_the_ones_xiaomi_accepts():
    """The values that every release has sent for this secret and nonce."""
    assert encrypt_params(URL, {"data": "{}"}, ssecurity=SSECURITY, nonce=NONCE) == {
        "data": "qj4=",
        "rc4_hash__": "qwS/pB+tf3Y+QTB+OZ6s3uTJ/h1+ounWgXr9ug==",
        "signature": "7hgJ4u1Sf7r53qJE5afpCgQjJkM=",
        "ssecurity": SSECURITY,
        "_nonce": NONCE,
    }


def test_an_answer_is_decrypted_with_the_key_of_its_request():
    fields = encrypt_params(URL, {"data": "áé"}, ssecurity=SSECURITY, nonce=NONCE)
    key = sign_nonce(SSECURITY, NONCE)
    assert decrypt(key, fields["data"]).decode() == "áé"


def test_a_nonce_ends_with_the_minute_and_never_repeats():
    nonces = {generate_nonce(120_000) for _ in range(5)}
    assert len(nonces) == 5
    assert {base64.b64decode(nonce)[8:] for nonce in nonces} == {b"\0\0\0\2"}

from custom_components.xiaomi_vacuum.cloud.redaction import response_key_names


def test_an_answer_is_described_by_its_keys_only():
    assert response_key_names({"passToken": "secret", "code": 1}) == "code, passToken"


def test_an_answer_that_is_not_an_object_is_described_by_its_type():
    assert response_key_names({}) == "<empty>"
    assert response_key_names(["secret"]) == "<list>"

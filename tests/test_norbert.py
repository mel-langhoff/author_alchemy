from author_alchemy.norbert_commands import route

def test_routes():
    assert route('check spelling and grammar') == ['spelling','grammar']
    assert route('change margins') == ['layout']
    assert route('find and replace') == ['replace','find']
    assert route('do not replace anything') == []
    assert route('hello') == []

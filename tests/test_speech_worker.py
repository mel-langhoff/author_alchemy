import queue
from author_alchemy import speech_worker as sw

class VoiceToken:
    def GetDescription(self):
        return 'Desktop voice'

class Voices:
    Count=1
    def Item(self,index):
        return VoiceToken()

class FakeVoice:
    def __init__(self):
        self.Voice=VoiceToken()
        self.calls=[]
        self.waits=0
    def GetVoices(self):
        return Voices()
    def Speak(self,text,flags):
        self.calls.append((text,flags))
    def Pause(self):
        self.calls.append('pause')
    def Resume(self):
        self.calls.append('resume')
    def WaitUntilDone(self,timeout):
        self.waits+=1
        return self.waits>=2

def test_sapi_protocol(monkeypatch):
    voice=FakeVoice()
    commands=queue.Queue()
    for command in [
        '\t'.join(['SPEAK','token',sw.encode('Desktop voice'),'2',sw.encode('Hello <speak> 😀')]),
        'PAUSE\ttoken','RESUME\ttoken','QUIT',
    ]:
        commands.put(command)
    out=[]
    monkeypatch.setattr(sw,'emit',lambda *fields:out.append(fields))
    sw.run(voice,lambda:None,commands)
    assert voice.calls==[('Hello <speak> 😀',17),'pause','resume']
    assert voice.Rate==2 and voice.Volume==100
    assert ('STARTED','token') in out and ('DONE','token') in out
    assert ('PAUSED','token') in out and ('RESUMED','token') in out

def test_no_voice(monkeypatch):
    voice=FakeVoice()
    voice.GetVoices=lambda:type('Empty',(),{'Count':0})()
    out=[]
    monkeypatch.setattr(sw,'emit',lambda *fields:out.append(fields))
    sw.run(voice,lambda:None,queue.Queue())
    assert out[0][0]=='FATAL'
    assert 'No Windows desktop' in sw.decode(out[0][1])

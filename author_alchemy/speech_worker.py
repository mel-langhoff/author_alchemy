"""Windows SAPI 5 speech worker. All manuscript text stays in this process pipe."""
import base64
import queue
import sys
import threading


def encode(text):
    return base64.b64encode(text.encode('utf-8')).decode('ascii')


def decode(text):
    return base64.b64decode(text, validate=True).decode('utf-8')


def emit(*fields):
    print('\t'.join(fields), flush=True)


def error_detail(exc):
    # Never echo text, a COM exception description, or an arbitrary command.
    hresult = getattr(exc, 'hresult', None)
    return f' ({exc.__class__.__name__}, 0x{hresult & 0xffffffff:08X})' if isinstance(hresult, int) else f' ({exc.__class__.__name__})'


def run(voice, pump, commands):
    """Drive a local SAPI voice from a serialized, allowlisted command queue."""
    voices = {}
    collection = voice.GetVoices()
    for i in range(collection.Count):
        installed = collection.Item(i)
        name = installed.GetDescription()
        if name not in voices:
            voices[name] = installed
            emit('VOICE', encode(name))
    if not voices:
        emit('FATAL', encode('No Windows desktop speech voices were found. Install a local speech voice in Windows Settings.'))
        return
    emit('DEFAULT', encode(voice.Voice.GetDescription()))
    emit('READY')
    token = None
    paused = False
    try:
        while True:
            pump()
            try:
                command = commands.get(timeout=.04)
            except queue.Empty:
                command = ''
            if command is None:
                break
            if command:
                fields = command.rstrip('\r\n').split('\t')
                kind = fields[0]
                request = fields[1] if len(fields) > 1 else ''
                if kind == 'QUIT':
                    break
                try:
                    if kind == 'SPEAK' and len(fields) == 5:
                        if token is not None:
                            raise RuntimeError('Already speaking')
                        name = decode(fields[2])
                        if name:
                            voice.Voice = voices[name]
                        voice.Rate = max(-10, min(10, int(fields[3])))
                        voice.Volume = 100
                        # Async (1) | plain text only (16). Never interpret manuscript markup.
                        voice.Speak(decode(fields[4]), 17)
                        token = request
                        paused = False
                        emit('STARTED', token)
                    elif kind == 'PAUSE' and request == token and not paused:
                        voice.Pause()
                        paused = True
                        emit('PAUSED', token)
                    elif kind == 'RESUME' and request == token and paused:
                        voice.Resume()
                        paused = False
                        emit('RESUMED', token)
                except Exception as exc:
                    emit('ERROR', request, encode('Windows SAPI could not perform the speech command' + error_detail(exc)))
            if token is not None and not paused:
                try:
                    done = voice.WaitUntilDone(0)
                except Exception as exc:
                    emit('ERROR', token, encode('Windows audio stopped' + error_detail(exc)))
                    token = None
                else:
                    if done:
                        emit('DONE', token)
                        token = None
    finally:
        if token is not None:
            try:
                if paused:
                    voice.Resume()
                voice.Speak('', 3)  # async and purge our speech queue
            except Exception:
                pass


def main():
    try:
        import pythoncom
        from win32com.client import Dispatch
    except ImportError:
        emit('FATAL', encode('The local Windows speech dependency is missing. Run Install-Speech.cmd in the Author Alchemy folder.'))
        return
    pythoncom.CoInitialize()
    try:
        voice = Dispatch('SAPI.SpVoice')
        commands = queue.Queue()
        def reader():
            try:
                for line in sys.stdin:
                    commands.put(line)
                    if line.rstrip('\r\n') == 'QUIT':
                        break
            finally:
                commands.put(None)
        thread = threading.Thread(target=reader, daemon=True)
        thread.start()
        run(voice, pythoncom.PumpWaitingMessages, commands)
        del voice
    except Exception as exc:
        emit('FATAL', encode('Windows could not initialize its local voice engine' + error_detail(exc)))
    finally:
        pythoncom.CoUninitialize()


if __name__ == '__main__':
    main()

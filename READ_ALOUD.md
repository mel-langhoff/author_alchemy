# Norbert · Read aloud (2.1.1 Alpha)

For your existing Windows x64 Python 3.14 virtual environment, install the included offline package once:

    python -m pip install --no-index --find-links=speech_wheels pywin32==312

Alternatively double-click Install-Speech.cmd. Start.cmd attempts the offline install if the dependency is missing. The wheel is for 64-bit Windows CPython 3.14; other Python versions need their own matching wheel. The main application can still run without this optional package. The wheel includes its upstream license files.

Open View > Read aloud or press Ctrl+Alt+R. Use Test voice first. The short test phrase is independent of any manuscript. If it speaks but the manuscript does not, confirm the selected reading scope and press Play. If the progress reaches the end silently, check the current Windows sound output and volume mixer.

Choose Entire manuscript, Current chapter, Selected text, or From cursor. For a chapter, position the editor cursor in the desired chapter first. Chapter boundaries use the application's detected chapter headings. Cover artwork and private notes are not read. Embedded objects are skipped.

Choose a Windows desktop voice and a speaking rate (0 = normal). Play creates a fixed copy of the selected body text in memory. It reads passages and displays progress. Pause and Resume use SAPI native controls. Stop interrupts the process; Play starts a fresh session. Editing while listening does not change the current reading copy. Close the player or change projects to stop listening.

The new backend uses the Windows SAPI 5 desktop voice engine directly through pywin32, rather than the previous PowerShell bridge. It needs an installed desktop voice and working audio output. It does not require Ollama, a microphone, cloud TTS, paid services, or a network connection. Passages go to the local private worker over standard input. No audio file or transcript is created. Voice names depend on installed Windows desktop voices. Modern voices that exist only in other speech APIs may not be listed.

The direct Windows SAPI implementation could not be executed in the Linux test environment. Player behavior, SAPI command sequences and process I/O were tested with simulated voice workers. A real Windows listening test is required.

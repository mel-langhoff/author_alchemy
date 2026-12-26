# Offline Windows speech bridge. Manuscript data arrives only over standard input.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$reference = [System.Speech.Synthesis.SpeechSynthesizer].Assembly.Location
Add-Type -ReferencedAssemblies @('System.dll','System.Core.dll',$reference) -TypeDefinition @'
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Globalization;
using System.Speech.Synthesis;
using System.Text;
using System.Threading;

public static class AlchemySpeech {
    private static readonly object OutputLock = new object();
    private static string Encode(string s) {
        return Convert.ToBase64String(Encoding.UTF8.GetBytes(s ?? ""));
    }
    private static string Decode(string s) {
        return Encoding.UTF8.GetString(Convert.FromBase64String(s));
    }
    private static void Emit(params string[] fields) {
        lock (OutputLock) {
            Console.WriteLine(String.Join("\t", fields));
            Console.Out.Flush();
        }
    }
    public static void Run() {
        var queue = new BlockingCollection<string>();
        var reader = new Thread(delegate() {
            try {
                string line;
                while ((line = Console.ReadLine()) != null) queue.Add(line);
            } finally { queue.CompleteAdding(); }
        });
        reader.IsBackground = true;
        reader.Start();
        using (var synth = new SpeechSynthesizer()) {
            var prompts = new Dictionary<Prompt, string>();
            synth.SetOutputToDefaultAudioDevice();
            synth.SpeakCompleted += delegate(object sender, SpeakCompletedEventArgs args) {
                string id;
                lock (prompts) {
                    if (!prompts.TryGetValue(args.Prompt, out id)) return;
                    prompts.Remove(args.Prompt);
                }
                if (args.Cancelled) Emit("CANCELLED", id);
                else if (args.Error != null) Emit("ERROR", id, Encode("Windows speech could not finish this passage."));
                else Emit("DONE", id);
            };
            foreach (InstalledVoice voice in synth.GetInstalledVoices()) {
                if (voice.Enabled) Emit("VOICE", Encode(voice.VoiceInfo.Name));
            }
            Emit("DEFAULT", Encode(synth.Voice.Name));
            Emit("READY");
            foreach (string line in queue.GetConsumingEnumerable()) {
                string[] fields = line.Split('\t');
                string id = fields.Length > 1 ? fields[1] : "";
                try {
                    if (fields[0] == "QUIT") break;
                    else if (fields[0] == "SPEAK" && fields.Length == 5) {
                        string voice = Decode(fields[2]);
                        if (voice.Length > 0 && synth.Voice.Name != voice) synth.SelectVoice(voice);
                        synth.Rate = Math.Max(-10, Math.Min(10, Int32.Parse(fields[3], CultureInfo.InvariantCulture)));
                        var prompt = new Prompt(Decode(fields[4]));
                        lock (prompts) prompts.Add(prompt, id);
                        synth.SpeakAsync(prompt);
                    } else if (fields[0] == "PAUSE") {
                        if (synth.State == SynthesizerState.Speaking) synth.Pause();
                        if (synth.State == SynthesizerState.Paused) Emit("PAUSED", id);
                    } else if (fields[0] == "RESUME") {
                        if (synth.State == SynthesizerState.Paused) synth.Resume();
                        if (synth.State == SynthesizerState.Speaking) Emit("RESUMED", id);
                    }
                } catch (Exception) {
                    Emit("ERROR", id, Encode("Windows speech could not start or control this passage."));
                }
            }
            synth.SpeakAsyncCancelAll();
        }
    }
}
'@
[AlchemySpeech]::Run()

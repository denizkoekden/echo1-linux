// SPDX-License-Identifier: GPL-2.0-only
// abspielen.swift: WAV nur auf EINEM benannten Ausgabegerät abspielen, die Standardausgabe bleibt unberührt.
// Aufruf: abspielen <Namensteil> <datei.wav|-> [lautstärke 0..1]; "-" prüft nur, ob das Gerät da ist.
import AppKit
import CoreAudio

func prop<T>(_ id: AudioObjectID, _ sel: AudioObjectPropertySelector, _ scope: AudioObjectPropertyScope, _ null: T) -> [T] {
    var a = AudioObjectPropertyAddress(mSelector: sel, mScope: scope, mElement: kAudioObjectPropertyElementMain)
    var n: UInt32 = 0
    guard AudioObjectGetPropertyDataSize(id, &a, 0, nil, &n) == 0, n > 0 else { return [] }
    var v = [T](repeating: null, count: Int(n) / MemoryLayout<T>.stride)
    return AudioObjectGetPropertyData(id, &a, 0, nil, &n, &v) == 0 ? v : []
}
func text(_ id: AudioObjectID, _ sel: AudioObjectPropertySelector) -> String {
    (prop(id, sel, kAudioObjectPropertyScopeGlobal, "" as CFString).first ?? "" as CFString) as String
}
let arg = CommandLine.arguments
guard arg.count > 2 else { print("abspielen <Namensteil> <datei|-> [lautstärke]"); exit(2) }
let aus = prop(AudioObjectID(kAudioObjectSystemObject), kAudioHardwarePropertyDevices, kAudioObjectPropertyScopeGlobal, AudioObjectID(0))
    .filter { !prop($0, kAudioDevicePropertyStreams, kAudioObjectPropertyScopeOutput, AudioObjectID(0)).isEmpty }
    .filter { text($0, kAudioObjectPropertyName).localizedCaseInsensitiveContains(arg[1]) }
guard aus.count == 1 else { print("Kein eindeutiges Ausgabegerät für \(arg[1]): \(aus.count) Treffer"); exit(1) }
print("Ausgabe: \(text(aus[0], kAudioObjectPropertyName))"); fflush(stdout)
if arg[2] == "-" { exit(0) }
guard let s = NSSound(contentsOfFile: arg[2], byReference: true) else { print("Datei nicht lesbar"); exit(1) }
s.playbackDeviceIdentifier = text(aus[0], kAudioDevicePropertyDeviceUID)
s.volume = arg.count > 3 ? Float(arg[3]) ?? 0.5 : 0.5
guard s.play() else { print("Wiedergabe fehlgeschlagen"); exit(1) }
while s.isPlaying { RunLoop.current.run(until: Date().addingTimeInterval(0.1)) }

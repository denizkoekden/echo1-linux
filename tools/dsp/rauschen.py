# SPDX-License-Identifier: GPL-2.0-only
"""rauschen.py: rosa Rauschen, 48 kHz stereo s16, immer dieselbe Folge."""
import array, math, random


def rauschen(sek, db):	# rosa angenähert, weil Sprache und Musik auch tiefenlastig sind
    random.seed(1); b = [0.0] * 3; d = []
    for i in range(int(48000 * sek)):
        w = random.gauss(0, 1); b[0] = .99765 * b[0] + w * .0990460; b[1] = .963 * b[1] + w * .2965164; b[2] = .57 * b[2] + w * 1.0526913
        d.append(b[0] + b[1] + b[2] + w * .1848)
    e = math.sqrt(sum(x * x for x in d) / len(d)); k = 32768 * 10 ** (db / 20) / e
    o = array.array("h")
    for i, x in enumerate(d):
        v = max(-32768, min(32767, round(x * k * min(1, i / 4800, (len(d) - i) / 4800)))); o.extend((v, v))
    return o

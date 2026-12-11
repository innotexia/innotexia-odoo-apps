/** @odoo-module **/

/**
 * Sound and vibration after a scan. No audio file: a short tone is generated
 * with WebAudio, which works offline and on every recent mobile browser.
 */
let audioContext = null;

function tone(frequency, duration, when = 0) {
    try {
        const Ctx = window.AudioContext || window.webkitAudioContext;
        if (!Ctx) {
            return;
        }
        audioContext = audioContext || new Ctx();
        const osc = audioContext.createOscillator();
        const gain = audioContext.createGain();
        osc.type = "sine";
        osc.frequency.value = frequency;
        gain.gain.value = 0.15;
        osc.connect(gain);
        gain.connect(audioContext.destination);
        const start = audioContext.currentTime + when;
        osc.start(start);
        osc.stop(start + duration);
    } catch {
        // Sound is a nice-to-have: never break the scan for it.
    }
}

function vibrate(pattern) {
    try {
        if (navigator.vibrate) {
            navigator.vibrate(pattern);
        }
    } catch {
        // ignore
    }
}

export function feedback(level, enabled = true) {
    if (!enabled) {
        return;
    }
    if (level === "error") {
        tone(220, 0.18);
        tone(180, 0.25, 0.2);
        vibrate([120, 60, 120]);
    } else if (level === "warning") {
        tone(520, 0.15);
        vibrate([80, 40, 80]);
    } else {
        tone(1320, 0.09);
        vibrate(50);
    }
}

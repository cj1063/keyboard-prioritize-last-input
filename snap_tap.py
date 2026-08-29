#!/usr/bin/env python3

import sys
import evdev
from evdev import InputDevice, UInput, ecodes as e

PAIRS = [
    (e.KEY_W, e.KEY_S),
    (e.KEY_A, e.KEY_D),
    (e.KEY_UP, e.KEY_DOWN),
    (e.KEY_LEFT, e.KEY_RIGHT),
    (e.KEY_Q, e.KEY_E),
]

def find_keyboard():
    if len(sys.argv) == 2:
        try:
            return InputDevice(sys.argv[1])
        except Exception as err:
            print(f"Error opening provided path {sys.argv[1]}: {err}")
            sys.exit(1)

    # Find all devices matching ROYUAN that are actual keyboards,
    # and prefer the one that supports standard text keys (like space or letters) over secondary nodes
    candidates = []
    for path in evdev.list_devices():
        try:
            dev = InputDevice(path)
            caps = dev.capabilities().get(e.EV_KEY, [])
            name = dev.name.lower()

            if "royuan" in name and e.KEY_W in caps and e.KEY_ENTER in caps:
                candidates.append(dev)
        except Exception:
            continue

    if not candidates:
        return None

    # If there are multiple nodes with the same name, pick the one with more key capabilities (the main keyboard node)
    candidates.sort(key=lambda d: len(d.capabilities().get(e.EV_KEY, [])), reverse=True)
    return candidates[0]

def main():
    device = find_keyboard()
    if not device:
        print("Error: Could not automatically find the ROYUAN keyboard.")
        print("Usage: sudo ./snap_tap.py /dev/input/eventX")
        sys.exit(1)

    pair_for = {}
    for first, second in PAIRS:
        pair_for[first] = (first, second)
        pair_for[second] = (first, second)

    ui = UInput.from_device(
        device,
        name="Linux Snap Tap Keyboard",
    )

    held = set()
    active = {}

    def send_key(key, value):
        ui.write(e.EV_KEY, key, value)
        ui.syn()

    try:
        device.grab()

        print(f"Keyboard found: {device.name} ({device.path})")
        print("Snap Tap active.")

        for event in device.read_loop():
            if event.type != e.EV_KEY:
                continue

            key = event.code
            value = event.value

            if value == 2:
                continue

            if key not in pair_for:
                send_key(key, value)
                continue

            pair = pair_for[key]
            other = pair[1] if pair[0] == key else pair[0]

            if value == 1:
                held.add(key)
                if active.get(pair) != key:
                    previous = active.get(pair)
                    if previous is not None:
                        send_key(previous, 0)
                    active[pair] = key
                    send_key(key, 1)

            elif value == 0:
                held.discard(key)
                if active.get(pair) == key:
                    send_key(key, 0)
                    if other in held:
                        active[pair] = other
                        send_key(other, 1)
                    else:
                        active.pop(pair, None)

    except KeyboardInterrupt:
        print("\nStopping...")

    finally:
        for key in set(active.values()):
            ui.write(e.EV_KEY, key, 0)
        ui.syn()
        try:
            device.ungrab()
        except Exception:
            pass
        ui.close()

if __name__ == "__main__":
    main()

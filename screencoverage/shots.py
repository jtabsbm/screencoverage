"""Generate a suggested shot list for each scene.

Every scene gets an establishing shot, per-character coverage (medium + close),
keyword-driven extra coverage (movement -> tracking, devices -> insert,
vehicles -> exterior), and a scene closer. Shot numbers are sequential and
unique within a scene.
"""

from __future__ import annotations

from .parser import Scene

MOVEMENT_WORDS = ("walks", "runs", "enters", "exits", "moves", "chases",
                  "flees", "paces", "dashes", "races", "crosses", "steps")
DEVICE_WORDS = ("phone", "text", "screen", "computer", "laptop", "tablet",
                "monitor", "letter", "note", "photograph", "photo")
VEHICLE_WORDS = ("car", "truck", "van", "bus", "train", "bike", "motorcycle",
                 "cab", "taxi")
VIOLENCE_WORDS = ("hits", "punches", "shoots", "fight", "gun", "knife",
                  "blood", "struggles", "grabs")


class ShotListGenerator:
    """Deterministic shot-list generator for parsed scenes."""

    def generate(self, scene: Scene) -> list[dict]:
        shots: list[dict] = []
        desc = scene.description.lower()

        def add(shot_type: str, subject: str, move: str = "STATIC",
                duration: str = "3-5s", notes: str = "") -> None:
            shots.append({
                "shot_number": f"{scene.number}.{len(shots) + 1}",
                "shot_type": shot_type,
                "subject": subject,
                "camera_move": move,
                "duration": duration,
                "notes": notes,
            })

        # 1. Establishing shot
        add("WIDE", f"Establishing: {scene.location}",
            "STATIC" if scene.scene_type == "EXT" else "SLOW PUSH",
            "5-8s", f"Establish {scene.location}"
                    + (f", {scene.time_of_day.lower()}" if scene.time_of_day else ""))

        # 2. Character coverage: medium + close for each speaking character
        for ch in scene.characters:
            add("MEDIUM", ch, "STATIC", "3-5s", f"Coverage for {ch}")
            add("CLOSE", ch, "STATIC", "2-3s", f"Reaction shot for {ch}")

        # 3. Keyword-driven coverage
        if any(w in desc for w in MOVEMENT_WORDS):
            add("WIDE", "Action coverage", "TRACKING", "5-10s",
                "Movement coverage")

        if any(w in desc for w in DEVICE_WORDS):
            add("INSERT", "Device / object detail", "STATIC", "2-3s",
                "Insert for on-screen or read content")

        if any(w in desc for w in VEHICLE_WORDS):
            add("EXT", "Vehicle approach/depart", "DOLLY", "4-6s",
                "Vehicle coverage")

        if any(w in desc for w in VIOLENCE_WORDS):
            add("MEDIUM", "Action beat", "HANDHELD", "3-6s",
                "Handheld for impact")

        # 4. Scene closer
        add("WIDE" if scene.scene_type.startswith("INT") else "MEDIUM",
            "Scene closer", "SLOW PULL", "3-5s", "Transition out")

        scene.shots = shots
        return shots

    def generate_all(self, scenes: list[Scene]) -> dict[int, list[dict]]:
        return {s.number: self.generate(s) for s in scenes}

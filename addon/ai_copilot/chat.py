# SPDX-License-Identifier: GPL-3.0-or-later
"""Conversation history kept between requests. No bpy imports here."""
MAX_TURNS = 6  # keeps requests small enough for free-tier token limits


class History:
    def __init__(self):
        self.clear()

    def clear(self):
        self.turns, self.owner = [], None

    def messages(self, owner):
        """Messages to resend. History from another provider or model is dropped."""
        if owner != self.owner:
            self.turns, self.owner = [], owner
        return [message for turn in self.turns for message in turn]

    def add(self, turn, prompt):
        if self.owner and self.owner[0] != "anthropic":
            # Old scene snapshots are stale and large: keep only what the user typed.
            turn = [{"role": "user", "content": prompt}, *turn[1:]]
        self.turns = (self.turns + [turn])[-MAX_TURNS:]

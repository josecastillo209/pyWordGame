import random
import os


LETTER_VALUES = {
    'E': 1, 'T': 1, 'A': 1, 'O': 1, 'I': 1, 'N': 1, 'S': 1, 'H': 1, 'R': 1,
    'D': 2, 'L': 2, 'C': 2, 'U': 2, 'M': 2,
    'W': 3, 'F': 3, 'G': 3, 'Y': 3, 'P': 3,
    'B': 4, 'V': 4, 'K': 5,
    'J': 8, 'X': 8, 'Q': 10, 'Z': 10
}

DIFFICULTY_THRESHOLDS = {
    "easy":   (0, 12),
    "normal": (13, 18),
    "hard":   (19, 999)
}

def word_score(word):
    return sum(LETTER_VALUES.get(c, 5) for c in word.upper())

def filter_words_by_difficulty(words, difficulty="normal"):
    low, high = DIFFICULTY_THRESHOLDS.get(difficulty.lower(), (13, 18))
    return [w for w in words if low <= word_score(w) <= high]

def load_words(filepath="words.txt"):
    """Load the 5-letter word list (looks next to this script)."""
    # Get the folder where this .py file lives
    script_dir = os.path.dirname(os.path.abspath(__file__))
    full_path = os.path.join(script_dir, filepath)
    
    with open(full_path, "r") as f:
        words = [line.strip().lower() for line in f if len(line.strip()) == 5]
    return words

def generate_puzzle(words, difficulty="normal", max_attempts=300):
    """
    Generate a 3-word 5x5 crossword.
    difficulty: "easy", "normal", or "hard"
    """
    # Filter the word list by difficulty score
    filtered = filter_words_by_difficulty(words, difficulty)
    
    # Safety: if the filtered list is too small, fall back to the full list
    if len(filtered) < 100:
        filtered = words

    words = [w.upper() for w in filtered]
    if not words:
        return None

    for attempt in range(max_attempts):
        # --- Word 1: center ---
        word1 = random.choice(words)
        horizontal = random.choice([True, False])

        if horizontal:
            # Middle row
            positions1 = [[3, c] for c in range(1, 6)]
        else:
            # Middle column
            positions1 = [[r, 3] for r in range(1, 6)]

        placed = {tuple(pos): word1[i] for i, pos in enumerate(positions1)}
        used_intersections = set()

        # Helper to try placing a crossing word
        def try_place_crossing(base_word, base_positions, used):
            available = [i for i in range(5) if i not in used]
            if not available:
                return None

            idx = random.choice(available)
            letter = base_word[idx]
            cross_pos = base_positions[idx]

            # Crossing direction is opposite of the base word
            cross_horizontal = not horizontal if base_word is word1 else horizontal

            candidates = []
            for offset in range(5):
                if cross_horizontal:
                    start_col = cross_pos[1] - offset
                    if start_col < 1 or start_col + 4 > 5:
                        continue
                    positions = [[cross_pos[0], start_col + i] for i in range(5)]
                else:
                    start_row = cross_pos[0] - offset
                    if start_row < 1 or start_row + 4 > 5:
                        continue
                    positions = [[start_row + i, cross_pos[1]] for i in range(5)]

                # Build pattern and check for conflicts
                pattern = [None] * 5
                conflict = False
                for i, pos in enumerate(positions):
                    tpos = tuple(pos)
                    if tpos in placed:
                        if i != offset and placed[tpos] != letter:
                            conflict = True
                            break
                        pattern[i] = placed[tpos]
                    # else pattern[i] stays None

                if conflict or pattern[offset] not in (None, letter):
                    continue

                # Find matching words
                for w in words:
                    if all(pattern[i] is None or w[i] == pattern[i] for i in range(5)):
                        if w[offset] == letter:
                            candidates.append((w, positions, idx))

            if not candidates:
                return None

            word, positions, used_idx = random.choice(candidates)
            return word, positions, used_idx

        # --- Word 2 ---
        result2 = try_place_crossing(word1, positions1, used_intersections)
        if not result2:
            continue
        word2, positions2, used_idx2 = result2
        used_intersections.add(used_idx2)
        for i, pos in enumerate(positions2):
            placed[tuple(pos)] = word2[i]

        # --- Word 3 (different intersection letter) ---
        result3 = try_place_crossing(word1, positions1, used_intersections)
        if not result3:
            continue
        word3, positions3, _ = result3
        for i, pos in enumerate(positions3):
            placed[tuple(pos)] = word3[i]

        # Success
        return [
            {"word": word1, "positions": positions1},
            {"word": word2, "positions": positions2},
            {"word": word3, "positions": positions3},
        ]

    # Failed after all attempts
    return None

# Quick test
if __name__ == "__main__":
    words = load_words()
    puzzle = generate_puzzle(words)
    if puzzle:
        for p in puzzle:
            print(p["word"], p["positions"])
    else:
        print("Failed to generate a puzzle")
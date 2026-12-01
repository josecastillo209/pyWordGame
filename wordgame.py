import time
import tkinter as tk
from puzzle_generator import load_words, generate_puzzle
from database import (
    get_or_create_player, update_player_name,
    record_solved_puzzle, get_player_stats
)
# ===== Load words =====
ALL_WORDS = load_words("words.txt")

FALLBACK_PUZZLE = [
    {"word": "APPLE", "positions": [[1,1],[1,2],[1,3],[1,4],[1,5]]},
    {"word": "PLANT", "positions": [[1,3],[2,3],[3,3],[4,3],[5,3]]},
    {"word": "GRAPE", "positions": [[3,1],[3,2],[3,3],[3,4],[3,5]]},
]


def make_puzzle():
    """Build a new crossword, or use the fallback if generation fails."""
    puzzle = generate_puzzle(ALL_WORDS)
    return puzzle if puzzle is not None else FALLBACK_PUZZLE

RULES_TEXT = """Find the hidden 5-letter words in the crossword.

1. Choose a difficulty: Easy, Medium, Hard, or Difficult.
2. You get a crossword grid of empty 5-letter slots and a list of clues.
3. Type a full 5-letter word and submit it.
4. If your guess matches a hidden word, that word is revealed on the grid.
5. Letters shared at crossings show up in the other words. Use those letters to figure out the remaining words.
6. A guess is rejected if it is the wrong length, not in the puzzle, or already solved. Incorrect guesses are tracked.
7. Keep guessing until every word is revealed and the puzzle is complete.
8. You can start another puzzle at the same difficulty or a different one.

Example: if you enter APPLE and it is one of the hidden words, the grid shows A P P L E. Those letters help you solve the words that cross it."""

def show_profile(root):
    player_id, name = get_or_create_player()
    stats = get_player_stats(player_id)

    win = tk.Toplevel(root)
    win.title("Player Profile")
    win.geometry("480x560")
    win.resizable(False, False)
    win.transient(root)

    tk.Label(win, text="Profile", font=("Arial", 20, "bold")).pack(pady=(16, 8))

    name_frame = tk.Frame(win)
    name_frame.pack(pady=5)
    tk.Label(name_frame, text="Name:", font=("Arial", 12)).pack(side="left")
    name_var = tk.StringVar(value=name)
    name_entry = tk.Entry(name_frame, textvariable=name_var, font=("Arial", 12), width=20)
    name_entry.pack(side="left", padx=5)

    def save_name():
        new_name = name_var.get().strip() or "Player"
        update_player_name(player_id, new_name)
        name_var.set(new_name)

    tk.Button(name_frame, text="Save", command=save_name).pack(side="left", padx=5)

    tk.Label(win, text=f"Total Solved: {stats['total']}", font=("Arial", 13, "bold")).pack(pady=(15, 5))

    diff_text = "  ".join(
        f"{d.capitalize()}: {stats['by_difficulty'].get(d, 0)}"
        for d in ["easy", "normal", "hard"]
    )
    tk.Label(win, text=diff_text, font=("Arial", 12)).pack(pady=(0, 10))

    tk.Label(win, text="History", font=("Arial", 14, "bold")).pack(anchor="w", padx=20)

    list_frame = tk.Frame(win)
    list_frame.pack(fill="both", expand=True, padx=20, pady=5)

    scrollbar = tk.Scrollbar(list_frame)
    scrollbar.pack(side="right", fill="y")

    history_list = tk.Listbox(list_frame, font=("Consolas", 11), yscrollcommand=scrollbar.set)
    history_list.pack(side="left", fill="both", expand=True)
    scrollbar.config(command=history_list.yview)

    for row in stats["history"]:
        mins, secs = divmod(row["time_seconds"], 60)
        line = f"{row['solved_at'][:16]}  {row['difficulty']:6}  Score {row['total_score']:3}  {row['guesses']:2}g  {mins:02d}:{secs:02d}"
        history_list.insert(tk.END, line)

    tk.Button(win, text="Close", font=("Arial", 12), width=12, command=win.destroy).pack(pady=12)

def calculate_total_score(words_data):
    """Sum the letter-value scores of all words in the puzzle."""
    from puzzle_generator import word_score
    return sum(word_score(w["word"]) for w in words_data)

def show_rules(root):
    """Open a window with the game rules. Focus the existing one if it is already open."""
    existing = getattr(root, "_rules_window", None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        existing.focus_set()
        return

    win = tk.Toplevel(root)
    root._rules_window = win
    win.title("Rules")
    win.geometry("460x520")
    win.resizable(False, False)
    win.transient(root)

    tk.Label(win, text="Rules", font=("Arial", 20, "bold")).pack(pady=(16, 8))

    body = tk.Label(
        win,
        text=RULES_TEXT,
        font=("Arial", 12),
        justify="left",
        wraplength=410,
        anchor="nw",
    )
    body.pack(fill="both", expand=True, padx=20, pady=(0, 8))

    tk.Button(win, text="Close", font=("Arial", 12), width=12, command=win.destroy).pack(pady=(0, 16))

    win.grab_set()
    win.focus_set()


def format_elapsed(seconds):
    """Return a stopwatch reading as MM:SS."""
    seconds = max(0, int(seconds))
    minutes, secs = divmod(seconds, 60)
    return f"{minutes:02d}:{secs:02d}"


def create_game(root, words_data, on_restart, difficulty="normal", on_quit=None, output_fn=print):
    """Builds the actual game screen inside the given parent."""
    game_frame = tk.Frame(root)

    title = tk.Label(game_frame, text="5×5 Crossword Grid", font=("Arial", 16, "bold"))
    title.pack(pady=10)

    # Guesses tracker and solve timer
    guesses = [0]
    info_frame = tk.Frame(game_frame)
    info_frame.pack(pady=(0, 5))
    guesses_label = tk.Label(info_frame, text="Guesses: 0", font=("Arial", 12))
    guesses_label.pack(pady=(0, 8))
    timer_label = tk.Label(info_frame, text="Time: 00:00", font=("Arial", 12))
    timer_label.pack(side="left", padx=12)

    started_at = time.monotonic()
    timer_job = [None]
    timer_running = [True]
    announced = [False]

    def tick():
        if not timer_running[0] or not game_frame.winfo_exists():
            return
        timer_label.config(text=f"Time: {format_elapsed(time.monotonic() - started_at)}")
        timer_job[0] = game_frame.after(1000, tick)

    def stop_timer():
        if not timer_running[0]:
            return time.monotonic() - started_at
        timer_running[0] = False
        if timer_job[0] is not None:
            try:
                game_frame.after_cancel(timer_job[0])
            except tk.TclError:
                pass
            timer_job[0] = None
        elapsed = time.monotonic() - started_at
        if game_frame.winfo_exists():
            timer_label.config(text=f"Time: {format_elapsed(elapsed)}")
        return elapsed

    # Status / completion message
    status_label = tk.Label(
        game_frame,
        text="",
        font=("Arial", 14, "bold"),
        fg="#2e7d32",
        wraplength=460,
    )
    status_label.pack(pady=(0, 12))

    grid_frame = tk.Frame(game_frame, padx=20, pady=15)
    grid_frame.pack()


    def show_completion(message):
        elapsed = stop_timer()
        text = f"{message} Time: {format_elapsed(elapsed)}"
        status_label.config(text=text, fg="#2e7d32")
        if not announced[0]:
            announced[0] = True
            output_fn(text)
            # Record the solved puzzle
            player_id, _ = get_or_create_player()
            total_score = calculate_total_score(words_data)
        record_solved_puzzle(
            player_id, 
            difficulty,          # you need to pass difficulty into create_gametotal_score,
            guesses[0],
            int(elapsed)
        )
       
    # Background grid
    background_grid = [[None for _ in range(5)] for _ in range(5)]
    for word_info in words_data:
        word = word_info["word"]
        for i, (r, c) in enumerate(word_info["positions"]):
            background_grid[r-1][c-1] = word[i]

    # Map each cell to the word(s) it belongs to
    cell_to_words = {}
    for word_idx, word_info in enumerate(words_data):
        for pos_idx, (r, c) in enumerate(word_info["positions"]):
            key = (r-1, c-1)
            if key not in cell_to_words:
                cell_to_words[key] = []
            cell_to_words[key].append((word_idx, pos_idx))

    cells = []
    for row in range(5):
        row_cells = []
        for col in range(5):
            has_letter = background_grid[row][col] is not None

            if has_letter:
                cell = tk.Entry(
                    grid_frame,
                    width=4,
                    font=("Arial", 20, "bold"),
                    justify="center",
                    relief="ridge",
                    borderwidth=2,
                    bg="#fff9c4",
                    fg="black",
                    insertbackground="black",
                    disabledforeground="black",
                )
                vcmd = (root.register(lambda s: len(s) <= 1), "%P")
                cell.config(validate="key", validatecommand=vcmd)
            else:
                cell = tk.Label(
                    grid_frame,
                    text="",
                    width=5,
                    height=2,
                    font=("Arial", 20, "bold"),
                    relief="flat",
                    bg="#e0e0e0"
                )

            cell.grid(row=row, column=col, padx=4, pady=4)
            row_cells.append(cell)
        cells.append(row_cells)

    # Track current word being typed
    current_word_idx = [None]
    current_pos = [0]

    def get_next_entry(word_idx, pos_idx):
        positions = words_data[word_idx]["positions"]
        if pos_idx + 1 < len(positions):
            nr, nc = positions[pos_idx + 1]
            return cells[nr-1][nc-1]
        return None

    def get_prev_entry(word_idx, pos_idx):
        positions = words_data[word_idx]["positions"]
        if pos_idx - 1 >= 0:
            pr, pc = positions[pos_idx - 1]
            return cells[pr-1][pc-1]
        return None

    def on_key(event, row, col):
        entry = cells[row][col]
        if not isinstance(entry, tk.Entry) or str(entry.cget("state")) == "disabled":
            return "break"

        key = (row, col)
        word_options = cell_to_words.get(key, [])
        if not word_options:
            return "break"

        chosen = None
        if current_word_idx[0] is not None:
            for w_idx, p_idx in word_options:
                if w_idx == current_word_idx[0]:
                    chosen = (w_idx, p_idx)
                    break
        if chosen is None:
            chosen = word_options[0]

        w_idx, p_idx = chosen
        current_word_idx[0] = w_idx
        current_pos[0] = p_idx

        if event.keysym == "BackSpace":
            entry.delete(0, tk.END)
            prev_entry = get_prev_entry(w_idx, p_idx)
            if prev_entry and isinstance(prev_entry, tk.Entry):
                current_word_idx[0] = w_idx
                current_pos[0] = p_idx - 1
                prev_entry.focus_set()
                prev_entry.select_range(0, tk.END)
            return "break"

        if event.char.isalpha():
            entry.delete(0, tk.END)
            entry.insert(0, event.char.upper())
            next_entry = get_next_entry(w_idx, p_idx)
            if next_entry and isinstance(next_entry, tk.Entry) and str(next_entry.cget("state")) != "disabled":
                current_word_idx[0] = w_idx
                current_pos[0] = p_idx + 1
                next_entry.focus_set()
                next_entry.select_range(0, tk.END)
            return "break"

        return "break"

    for r in range(5):
        for c in range(5):
            if isinstance(cells[r][c], tk.Entry):
                cells[r][c].bind("<Key>", lambda e, row=r, col=c: on_key(e, row, col))

    def on_click(event, row, col):
        key = (row, col)
        options = cell_to_words.get(key, [])
        if options:
            preferred = options[0]
            for opt in options:
                w_idx = opt[0]
                positions = words_data[w_idx]["positions"]
                if positions[0][0] == positions[-1][0]:  # horizontal
                    preferred = opt
                    break
            current_word_idx[0] = preferred[0]
            current_pos[0] = preferred[1]

    for r in range(5):
        for c in range(5):
            if isinstance(cells[r][c], tk.Entry):
                cells[r][c].bind("<Button-1>", lambda e, row=r, col=c: on_click(e, row, col))

    def is_puzzle_complete():
        for r in range(5):
            for c in range(5):
                if background_grid[r][c] is None:
                    continue
                entry = cells[r][c]
                if not isinstance(entry, tk.Entry):
                    continue
                if str(entry.cget("state")) != "disabled":
                    return False
                if entry.get().strip().upper() != background_grid[r][c]:
                    return False
        return True

    # ===== Letter feedback data =====
    all_puzzle_letters = set()
    for word_info in words_data:
        all_puzzle_letters.update(word_info["word"])

    letter_status = {letter: "unused" for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}

    def update_keyboard():
        for letter, status in letter_status.items():
            if letter not in letter_labels:
                continue
            if status == "green":
                letter_labels[letter].config(bg="#c8e6c9", fg="black")
            elif status == "yellow":
                letter_labels[letter].config(bg="#fff59d", fg="black")
            elif status == "red":
                letter_labels[letter].config(bg="#ef9a9a", fg="black")

    # ===== Check Letters =====
    def check_letters():
        guesses[0] += 1
        guesses_label.config(text=f"Guesses: {guesses[0]}")

        for r in range(5):
            for c in range(5):
                if background_grid[r][c] is None:
                    continue
                entry = cells[r][c]
                if not isinstance(entry, tk.Entry) or str(entry.cget("state")) == "disabled":
                    continue

                typed = entry.get().strip().upper()
                correct = background_grid[r][c]

                if not typed:
                    continue

                if typed == correct:
                    entry.config(bg="#c8e6c9", fg="black", state="disabled", disabledbackground="#c8e6c9", disabledforeground="black")
                    letter_status[typed] = "green"
                elif typed in all_puzzle_letters:
                    entry.config(bg="#fff59d", fg="black")
                    if letter_status[typed] != "green":
                        letter_status[typed] = "yellow"
                else:
                    entry.config(bg="#ef9a9a", fg="black")
                    if letter_status[typed] not in ("green", "yellow"):
                        letter_status[typed] = "red"

        update_keyboard()

        if is_puzzle_complete():
            show_completion(f"Game Complete! Solved in {guesses[0]} guess(es)!")
        else:
            status_label.config(text="")

    # Buttons
    button_frame = tk.Frame(game_frame)
    button_frame.pack(pady=15)

    tk.Button(button_frame, text="Check Letters", command=check_letters, font=("Arial", 12), width=14, pady=4).pack(side="left", padx=8)

    def reveal_all():
        for r in range(5):
            for c in range(5):
                letter = background_grid[r][c]
                if letter and isinstance(cells[r][c], tk.Entry):
                    cells[r][c].config(state="normal")
                    cells[r][c].delete(0, tk.END)
                    cells[r][c].insert(0, letter)
                    cells[r][c].config(bg="#c8e6c9", fg="black", state="disabled", disabledbackground="#c8e6c9", disabledforeground="black")
                    letter_status[letter] = "green"
        update_keyboard()
        if is_puzzle_complete():
            show_completion("Game Complete! (Revealed)")

    tk.Button(button_frame, text="Quit (Reveal All)", command=reveal_all, font=("Arial", 12), width=14, pady=4).pack(side="left", padx=8)
    tk.Button(button_frame, text="Restart", font=("Arial", 12), width=14, pady=4, command=on_restart).pack(side="left", padx=8)
    tk.Button(button_frame, text="Rules", command=lambda: show_rules(root), font=("Arial", 12)).pack(side="left", padx=5)


    root.bind("<Return>", lambda e: check_letters())

    # QWERTY Tracker
    keyboard_frame = tk.Frame(game_frame, pady=20)
    keyboard_frame.pack()

    rows = ["QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM"]
    letter_labels = {}

    for letters in rows:
        row_frame = tk.Frame(keyboard_frame)
        row_frame.pack()
        for letter in letters:
            lbl = tk.Label(
                row_frame,
                text=letter,
                width=3,
                height=1,
                font=("Arial", 12, "bold"),
                relief="raised",
                borderwidth=1,
                bg="#f0f0f0",
                fg="black"
            )
            lbl.pack(side="left", padx=3, pady=3)
            letter_labels[letter] = lbl

    def stop_timer_when_closed(event):
        if event.widget is game_frame:
            stop_timer()

    game_frame.bind("<Destroy>", stop_timer_when_closed)
    tick()
    return game_frame


def create_start_screen(root, on_start):
    """Creates the title / start screen with difficulty selection."""
    start_frame = tk.Frame(root)

    title = tk.Label(start_frame, text="Word Game", font=("Arial", 32, "bold"))
    title.pack(pady=(70, 15))

    subtitle = tk.Label(start_frame, text="5×5 Crossword Puzzle", font=("Arial", 16))
    subtitle.pack(pady=(0, 25))

    # Difficulty selection
    diff_label = tk.Label(start_frame, text="Difficulty", font=("Arial", 14, "bold"))
    diff_label.pack(pady=(10, 5))

    selected_difficulty = tk.StringVar(value="easy")

    diff_frame = tk.Frame(start_frame)
    diff_frame.pack(pady=5)

    for mode in ["easy", "normal", "hard"]:
        rb = tk.Radiobutton(
            diff_frame,
            text=mode.capitalize(),
            variable=selected_difficulty,
            value=mode,
            font=("Arial", 12),
            indicatoron=0,      # button style
            width=10,
            pady=6
        )
        rb.pack(side="left", padx=10, pady=4)

    def start_with_difficulty():
        on_start(selected_difficulty.get())

    start_btn = tk.Button(
        start_frame,
        text="Start Game",
        font=("Arial", 16),
        width=15,
        height=2,
        command=start_with_difficulty
    )
    start_btn.pack(pady=25)

    rules_btn = tk.Button(
        start_frame,
        text="Rules",
        font=("Arial", 16),
        width=15,
        height=2,
        command=lambda: show_rules(root),
    )
    rules_btn.pack(pady=12)

    profile_btn = tk.Button(
        start_frame,
        text="Profile",
        font=("Arial", 16),
        width=15,
        height=2,
        command=lambda: show_profile(root)
)
    profile_btn.pack(pady=12)

    return start_frame


def main():
    root = tk.Tk()
    root.title("Word Game")
    root.geometry("560x780")
    root.resizable(False, False)

    root.update_idletasks()
    width = root.winfo_width()
    height = root.winfo_height()
    x = (root.winfo_screenwidth() // 2) - (width // 2)
    y = (root.winfo_screenheight() // 2) - (height // 2)
    root.geometry(f"{width}x{height}+{x}+{y}")
    
    def show_game(difficulty):
        # Clear everything currently on the window
        for widget in root.winfo_children():
            widget.destroy()

        # Generate the puzzle
        words_data = generate_puzzle(ALL_WORDS, difficulty=difficulty)
        if words_data is None:
            words_data = [
                {"word": "APPLE", "positions": [[1,1],[1,2],[1,3],[1,4],[1,5]]},
                {"word": "PLANT", "positions": [[1,3],[2,3],[3,3],[4,3],[5,3]]},
                {"word": "GRAPE", "positions": [[3,1],[3,2],[3,3],[3,4],[3,5]]},
            ]

        def restart():
            # Clear everything and rebuild the start screen
            for widget in root.winfo_children():
                widget.destroy()
            new_start = create_start_screen(root, show_game)
            new_start.pack(fill="both", expand=True)

        # Create and show the game
        game_frame = create_game(root, words_data, restart, difficulty=difficulty)
        game_frame.pack(fill="both", expand=True)

    # Create start screen
    start_frame = create_start_screen(root, show_game)
    start_frame.pack(fill="both", expand=True)

    root.mainloop()


if __name__ == "__main__":
    main()
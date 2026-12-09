
import streamlit as st
import chess
import chess.engine
import shutil
import os

st.set_page_config(
    page_title="Anime Chess: Power Arena",
    page_icon="⚡",
    layout="wide"
)

# ---------- DESIGN ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@600;800;900&display=swap');

.stApp {
    background: radial-gradient(circle at 50% 0%, #31245c, #17152b 42%, #0b0b16);
    color: white;
}
h1,h2,h3 {font-family:Orbitron,sans-serif!important}
h1 {color:#f4d8ff!important;text-shadow:0 0 18px #a855f7}

div[data-testid="stButton"] button {
    border:1px solid #6d5aa5;
    border-radius:10px;
    background:#28213f;
    color:white;
    font-weight:800;
    min-height:42px;
}
div[data-testid="stButton"] button:hover {
    border-color:#f0abfc;
    background:#49316b;
    color:white;
}
.hero {
    background:linear-gradient(110deg,#3b2468,#202c56,#5a255f);
    border:1px solid #a78bfa;
    border-radius:18px;
    padding:20px 24px;
    margin-bottom:16px;
    box-shadow:0 10px 35px #0008;
}
.hero h1 {margin:0;font-size:clamp(25px,4vw,42px)}
.hero p {color:#eadcff}
.panel {
    background:#19172b;
    border:1px solid #4d426f;
    border-radius:15px;
    padding:15px;
    margin-bottom:12px;
}
@keyframes burst {
    0% {transform:scale(.75);opacity:0;filter:brightness(2)}
    35% {transform:scale(1.05);opacity:1;filter:brightness(1.8)}
    100% {transform:scale(1);opacity:1;filter:brightness(1)}
}
.power-burst {
    margin:12px 0;
    padding:18px;
    text-align:center;
    border-radius:14px;
    border:2px solid #c084fc;
    background:linear-gradient(100deg,#111a45,#592b78,#182d60);
    color:white;
    font-family:Orbitron,sans-serif;
    font-size:clamp(16px,2.4vw,25px);
    text-shadow:0 0 16px #c084fc;
    box-shadow:0 0 30px #9333ea88;
    animation:burst 1.8s ease-out both;
}
div[data-testid="stMetric"] {
    background:#211c36;
    border:1px solid #4c3b70;
    padding:10px;
    border-radius:12px;
}
</style>

<div class="hero">
<h1>⚡ ANIME CHESS: POWER ARENA ⚡</h1>
<p>Choose your anime champion. Build your opponent. Change the rules of the battlefield.</p>
</div>
""", unsafe_allow_html=True)


# ---------- CHARACTERS ----------
CHARACTERS = {
    "Gojo Satoru": (
        "🔵", "HOLLOW PURPLE",
        "Erase every opposing piece on a selected file."
    ),
    "Ryomen Sukuna": (
        "👹", "DISMANTLE",
        "Attack opposing pieces along a diagonal."
    ),
    "Naruto Uzumaki": (
        "🍥", "SHADOW CLONE",
        "Get one bonus move."
    ),
    "Monkey D. Luffy": (
        "🏴‍☠️", "GUM-GUM ROCKET",
        "Remove one opposing piece."
    ),
    "Ichigo Kurosaki": (
        "⚔️", "GETSUGA TENSHO",
        "Erase every opposing piece on a selected rank."
    ),
    "Sasuke Uchiha": (
        "⚡", "AMATERASU",
        "Remove the first opposing piece on a selected file."
    ),
    "Tanjiro Kamado": (
        "🌊", "WATER BREATHING",
        "Remove an opposing piece near your king."
    )
}

PIECES = {
    chess.KING: "♔",
    chess.QUEEN: "♕",
    chess.ROOK: "♖",
    chess.BISHOP: "♗",
    chess.KNIGHT: "♘",
    chess.PAWN: "♙"
}

BLACK_PIECES = {
    chess.KING: "♚",
    chess.QUEEN: "♛",
    chess.ROOK: "♜",
    chess.BISHOP: "♝",
    chess.KNIGHT: "♞",
    chess.PAWN: "♟"
}

NAMES = {
    chess.PAWN: "Pawn",
    chess.KNIGHT: "Knight",
    chess.BISHOP: "Bishop",
    chess.ROOK: "Rook",
    chess.QUEEN: "Queen",
    chess.KING: "King"
}


# ---------- CHESS SETUP ----------
def make_starting_board(enemy_piece_count):
    board = chess.Board()

    black_order = [
        chess.D8, chess.A8, chess.H8,
        chess.C8, chess.F8, chess.B8,
        chess.G8, chess.E7, chess.D7,
        chess.A7, chess.H7, chess.B7,
        chess.C7, chess.F7, chess.G7
    ]

    keep = set(black_order[:max(0, enemy_piece_count - 1)])

    for square in black_order:
        if square not in keep:
            board.remove_piece_at(square)

    return board


def engine_path():
    env = os.environ.get("STOCKFISH_PATH")

    if env and os.path.isfile(env):
        return env

    return shutil.which("stockfish") or shutil.which("stockfish.exe")


def get_engine():
    if "engine" not in st.session_state or st.session_state.engine is None:
        path = engine_path()

        if not path:
            return None

        st.session_state.engine = chess.engine.SimpleEngine.popen_uci(path)

        try:
            st.session_state.engine.configure({
                "Threads": 2,
                "Hash": 256
            })
        except Exception:
            pass

    return st.session_state.engine


# ---------- NEW GAME ----------
def new_game(character, count):
    st.session_state.board = make_starting_board(count)
    st.session_state.character = character
    st.session_state.enemy_count = count
    st.session_state.power_used = False
    st.session_state.selected_square = None
    st.session_state.log = []
    st.session_state.message = "Your turn!"
    st.session_state.shadow_clone = False
    st.session_state.last_power = ""


if "board" not in st.session_state:
    new_game("Gojo Satoru", 16)

if "engine" not in st.session_state:
    st.session_state.engine = None


# ---------- STOCKFISH ----------
def stockfish_turn():
    board = st.session_state.board

    if board.is_game_over():
        return

    engine = get_engine()

    if engine is None:
        st.session_state.message = (
            "Stockfish not found. Check packages.txt."
        )
        return

    try:
        result = engine.play(
            board,
            chess.engine.Limit(time=1.5)
        )

        board.push(result.move)

        st.session_state.log.append(
            "Stockfish: " + result.move.uci()
        )

        st.session_state.message = "Stockfish played. Your turn!"

    except Exception as error:
        st.session_state.message = str(error)


# ---------- PLAYER MOVE ----------
def finish_player_turn(move):
    board = st.session_state.board

    if move not in board.legal_moves:
        st.session_state.message = "Illegal move."
        return

    board.push(move)

    st.session_state.log.append(
        "You: " + move.uci()
    )

    st.session_state.selected_square = None

    if board.is_game_over():
        return

    if st.session_state.shadow_clone:
        st.session_state.shadow_clone = False
        board.turn = chess.WHITE
        st.session_state.message = (
            "SHADOW CLONE! You have another move!"
        )
        return

    stockfish_turn()


# ---------- ANIME POWERS ----------
def use_power(target=None, axis=None, direction=None):
    board = st.session_state.board
    character = st.session_state.character
    removed = []

    if character == "Gojo Satoru":

        file_index = ord(axis) - ord("a")

        removed = [
            sq for sq, p in board.piece_map().items()
            if p.color == chess.BLACK
            and p.piece_type != chess.KING
            and chess.square_file(sq) == file_index
        ]

    elif character == "Ichigo Kurosaki":

        rank_index = int(axis) - 1

        removed = [
            sq for sq, p in board.piece_map().items()
            if p.color == chess.BLACK
            and p.piece_type != chess.KING
            and chess.square_rank(sq) == rank_index
        ]

    elif character == "Sasuke Uchiha":

        file_index = ord(axis) - ord("a")

        candidates = [
            sq for sq, p in board.piece_map().items()
            if p.color == chess.BLACK
            and p.piece_type != chess.KING
            and chess.square_file(sq) == file_index
        ]

        if candidates:
            removed = [
                max(candidates, key=chess.square_rank)
            ]

    elif character in (
        "Monkey D. Luffy",
        "Tanjiro Kamado"
    ):
        removed = [target]

    elif character == "Ryomen Sukuna":

        f0 = chess.square_file(target)
        r0 = chess.square_rank(target)

        df, dr = direction

        f = f0 + df
        r = r0 + dr

        while 0 <= f < 8 and 0 <= r < 8:

            sq = chess.square(f, r)
            p = board.piece_at(sq)

            if (
                p
                and p.color == chess.BLACK
                and p.piece_type != chess.KING
            ):
                removed.append(sq)

            f += df
            r += dr

    for sq in removed:
        if sq is not None:
            board.remove_piece_at(sq)

    st.session_state.power_used = True

    st.session_state.last_power = (
        CHARACTERS[character][1]
    )

    st.session_state.log.append(
        f"{CHARACTERS[character][1]}: "
        f"{len(removed)} piece(s) removed."
    )

    st.session_state.selected_square = None

    if character == "Naruto Uzumaki":
        st.session_state.shadow_clone = True
        st.session_state.message = (
            "SHADOW CLONE ACTIVATED! Make your move."
        )
        return

    if board.is_game_over():
        return

    board.turn = chess.BLACK
    stockfish_turn()


# ---------- SIDEBAR ----------
with st.sidebar:

    st.header("🎮 Arena setup")

    character_choice = st.selectbox(
        "Choose your anime character",
        list(CHARACTERS.keys()),
        index=list(CHARACTERS).index(
            st.session_state.character
        )
    )

    enemy_count = st.slider(
        "Stockfish pieces (including king)",
        1, 16,
        st.session_state.enemy_count
    )

    st.caption(
        "Stockfish always keeps its king."
    )

    if st.button(
        "⚔️ Start new match",
        use_container_width=True
    ):
        new_game(character_choice, enemy_count)
        st.rerun()

    st.divider()

    emoji, power_name, power_desc = CHARACTERS[
        st.session_state.character
    ]

    st.markdown(
        f"### {emoji} {st.session_state.character}"
    )

    st.markdown(f"**{power_name}**")
    st.write(power_desc)

    st.caption("One ability per match.")

    if st.button(
        "↻ Restart current match",
        use_container_width=True
    ):
        new_game(
            st.session_state.character,
            st.session_state.enemy_count
        )
        st.rerun()


# ---------- MAIN LAYOUT ----------
board = st.session_state.board

left, right = st.columns([1.45, 1], gap="large")


# ---------- CHESSBOARD ----------
with left:

    st.subheader("♟️ THE BATTLEFIELD")

    st.caption(
        "Select your piece, then select its destination."
    )

    for rank in range(7, -1, -1):

        row = st.columns(8, gap="small")

        for file_idx in range(8):

            sq = chess.square(file_idx, rank)
            piece = board.piece_at(sq)

            square_name = chess.square_name(sq)

            if piece:

                if piece.color == chess.WHITE:

                    label = (
                        CHARACTERS[
                            st.session_state.character
                        ][0]
                        + "\n"
                        + PIECES[piece.piece_type]
                    )

                else:
                    label = BLACK_PIECES[
                        piece.piece_type
                    ]

            else:
                label = "·"

            label += "\n" + square_name

            with row[file_idx]:

                if st.button(
                    label,
                    key=f"square_{square_name}",
                    use_container_width=True
                ):

                    if (
                        board.turn != chess.WHITE
                        or board.is_game_over()
                    ):
                        st.session_state.message = (
                            "Wait for your turn."
                        )

                    elif (
                        piece
                        and piece.color == chess.WHITE
                    ):
                        st.session_state.selected_square = sq

                    elif (
                        st.session_state.selected_square
                        is not None
                    ):

                        from_sq = (
                            st.session_state.selected_square
                        )

                        moves = [
                            m for m in board.legal_moves
                            if m.from_square == from_sq
                            and m.to_square == sq
                        ]

                        if moves:

                            chosen_move = next(
                                (
                                    m for m in moves
                                    if m.promotion == chess.QUEEN
                                ),
                                moves[0]
                            )

                            finish_player_turn(chosen_move)

                        else:
                            st.session_state.message = (
                                "Illegal move."
                            )

                    st.rerun()

    if (
        st.session_state.selected_square is not None
        and board.turn == chess.WHITE
    ):

        possible = [
            chess.square_name(m.to_square)
            for m in board.legal_moves
            if m.from_square ==
            st.session_state.selected_square
        ]

        if possible:
            st.info(
                "Legal destinations: "
                + ", ".join(possible)
            )


# ---------- POWER ARENA ----------
with right:

    st.subheader("✨ POWER ARENA")

    if board.is_checkmate():

        st.success(
            "CHECKMATE — "
            + (
                "Stockfish wins!"
                if board.turn == chess.WHITE
                else "YOU WIN!"
            )
        )

    elif (
        board.is_stalemate()
        or board.is_insufficient_material()
    ):
        st.info("DRAW")

    elif board.is_check():
        st.warning("CHECK!")

    else:
        st.info(st.session_state.message)

    st.markdown(
        '<div class="panel">',
        unsafe_allow_html=True
    )

    st.markdown("**YOUR SPECIAL ABILITY**")

    if st.session_state.power_used:

        st.caption(
            "Used: " + st.session_state.last_power
        )

    elif (
        board.turn != chess.WHITE
        or board.is_game_over()
    ):

        st.caption("Available on your turn.")

    else:

        character = st.session_state.character

        if character in (
            "Gojo Satoru",
            "Sasuke Uchiha"
        ):

            file_choice = st.selectbox(
                "Choose a file",
                list("abcdefgh"),
                key="power_file"
            )

            if st.button(
                "🔮 Activate " + power_name,
                use_container_width=True
            ):

                use_power(axis=file_choice)
                st.rerun()

        elif character == "Ichigo Kurosaki":

            rank_choice = st.selectbox(
                "Choose a rank",
                [str(x) for x in range(1, 9)],
                key="power_rank"
            )

            if st.button(
                "⚔️ Activate Getsuga Tensho",
                use_container_width=True
            ):

                use_power(axis=rank_choice)
                st.rerun()

        elif character in (
            "Monkey D. Luffy",
            "Tanjiro Kamado"
        ):

            enemy_squares = [
                sq for sq, p in board.piece_map().items()
                if p.color == chess.BLACK
                and p.piece_type != chess.KING
            ]

            if character == "Tanjiro Kamado":

                king_sq = board.king(chess.WHITE)

                enemy_squares = [
                    sq for sq in enemy_squares
                    if max(
                        abs(
                            chess.square_file(sq)
                            - chess.square_file(king_sq)
                        ),
                        abs(
                            chess.square_rank(sq)
                            - chess.square_rank(king_sq)
                        )
                    ) <= 2
                ]

            if enemy_squares:

                target = st.selectbox(
                    "Choose an enemy piece",
                    enemy_squares,
                    format_func=lambda sq: (
                        f"{chess.square_name(sq)} — "
                        f"{NAMES[board.piece_at(sq).piece_type]}"
                    ),
                    key="power_target"
                )

                if st.button(
                    "💥 Activate " + power_name,
                    use_container_width=True
                ):

                    use_power(target=target)
                    st.rerun()

            else:
                st.caption("No valid targets.")

        elif character == "Ryomen Sukuna":

            origin = st.selectbox(
                "Attack starts from",
                [
                    chess.square_name(s)
                    for s in chess.SQUARES
                ],
                index=chess.SQUARE_NAMES.index("d4"),
                key="sukuna_origin"
            )

            direction_label = st.selectbox(
                "Diagonal direction",
                [
                    "↗ Up-right",
                    "↖ Up-left",
                    "↘ Down-right",
                    "↙ Down-left"
                ]
            )

            direction_map = {
                "↗ Up-right": (1, 1),
                "↖ Up-left": (-1, 1),
                "↘ Down-right": (1, -1),
                "↙ Down-left": (-1, -1)
            }

            if st.button(
                "👹 Activate Dismantle",
                use_container_width=True
            ):

                use_power(
                    target=chess.parse_square(origin),
                    direction=direction_map[direction_label]
                )

                st.rerun()

        elif character == "Naruto Uzumaki":

            if st.button(
                "🍥 Activate Shadow Clone",
                use_container_width=True
            ):

                use_power()
                st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)


    # ---------- MATCH STATS ----------
    st.markdown(
        '<div class="panel">',
        unsafe_allow_html=True
    )

    st.markdown("**📊 MATCH STATUS**")

    white_total = sum(
        1 for p in board.piece_map().values()
        if p.color == chess.WHITE
    )

    black_total = sum(
        1 for p in board.piece_map().values()
        if p.color == chess.BLACK
    )

    a, b = st.columns(2)

    a.metric("Your pieces", white_total)
    b.metric("Stockfish pieces", black_total)

    st.write(
        "**Engine:** Stockfish (maximum available settings)"
    )

    st.write(
        "**Turn:** "
        + ("You" if board.turn == chess.WHITE else "Stockfish")
    )

    st.markdown("</div>", unsafe_allow_html=True)


# ---------- MOVE HISTORY ----------
st.subheader("📜 MATCH HISTORY")

if st.session_state.log:

    st.code(
        "\n".join(st.session_state.log[-18:]),
        language="text"
    )

else:
    st.caption("Your moves will appear here.")

st.caption(
    "Anime powers are fantasy game mechanics. "
    "Kings cannot be removed."
)

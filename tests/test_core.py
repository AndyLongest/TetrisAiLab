from tetris_env.core import (
    BOARD_WIDTH,
    Placement,
    clear_lines,
    collides,
    empty_board,
    find_drop_y,
    piece_cells,
    place_piece,
    rotation_count,
)


def test_piece_rotations_are_normalized_and_unique():
    assert rotation_count("O") == 1
    assert rotation_count("I") == 2
    for piece in ("I", "O", "T", "S", "Z", "J", "L"):
        seen = set()
        for rotation in range(rotation_count(piece)):
            cells = piece_cells(piece, rotation)
            assert min(x for x, _ in cells) == 0
            assert min(y for _, y in cells) == 0
            assert cells not in seen
            seen.add(cells)


def test_collision_detects_walls_floor_and_blocks():
    board = empty_board()
    assert collides(board, "O", 0, -1, 0)
    assert collides(board, "O", 0, BOARD_WIDTH - 1, 0)
    assert collides(board, "O", 0, 4, 19)
    board[19][4] = 1
    assert collides(board, "O", 0, 3, 18)


def test_drop_place_and_clear_line():
    board = empty_board()
    for x in range(BOARD_WIDTH):
        board[19][x] = 1
    board[19][4] = 0
    board[19][5] = 0

    y = find_drop_y(board, "O", 0, 4)
    assert y == 18
    placed = place_piece(board, Placement("O", 0, 4, y))
    cleared, lines = clear_lines(placed)
    assert lines == 1
    assert cleared[19][4] == 1
    assert cleared[19][5] == 1

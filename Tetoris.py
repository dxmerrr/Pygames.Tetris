import pygame
import random
import sys

# CONFIG
CELL_SIZE = 30
COLS = 10
ROWS = 20
WIDTH = CELL_SIZE * COLS
HEIGHT = CELL_SIZE * ROWS
FPS = 60
FONT_SIZE = 24

# Colors
BLACK = (0, 0, 0)
GRAY = (40, 40, 40)
WHITE = (255, 255, 255)
COLORS = [
    (0, 240, 240),   # I - cyan
    (0, 0, 240),     # J - blue
    (240, 160, 0),   # L - orange
    (240, 240, 0),   # O - yellow
    (0, 240, 0),     # S - green
    (160, 0, 240),   # T - purple
    (240, 0, 0)      # Z - red
]

# Tetromino shapes (standard 7 pieces)
SHAPES = [
    # I
    [[0,0,0,0],
     [1,1,1,1],
     [0,0,0,0],
     [0,0,0,0]],
    # J
    [[1,0,0],
     [1,1,1],
     [0,0,0]],
    # L
    [[0,0,1],
     [1,1,1],
     [0,0,0]],
    # O
    [[1,1],
     [1,1]],
    # S
    [[0,1,1],
     [1,1,0],
     [0,0,0]],
    # T
    [[0,1,0],
     [1,1,1],
     [0,0,0]],
    # Z
    [[1,1,0],
     [0,1,1],
     [0,0,0]],
]

def rotate(shape):
    # rotate clockwise: transpose + reverse rows
    return [list(row) for row in zip(*shape[::-1])]

class Piece:
    def __init__(self, x, y, shape_id):
        self.x = x
        self.y = y
        self.shape_id = shape_id
        self.shape = SHAPES[shape_id]
        self.color = COLORS[shape_id]

    def rotate(self):
        self.shape = rotate(self.shape)

    @property
    def cells(self):
        """Yield (x,y) coords of filled cells relative to grid."""
        for r, row in enumerate(self.shape):
            for c, val in enumerate(row):
                if val:
                    yield self.x + c, self.y + r

class Board:
    def __init__(self, rows, cols):
        self.rows = rows
        self.cols = cols
        self.reset()

    def reset(self):
        self.grid = [[None for _ in range(self.cols)] for _ in range(self.rows)]
        self.score = 0
        self.level = 1
        self.lines = 0
        self.game_over = False

    def inside(self, x, y):
        # x must be within horizontal bounds; allow y to be negative so pieces
        # can spawn/rotate above the visible board without being considered invalid.
        return 0 <= x < self.cols and y < self.rows

    def valid(self, piece):
        for x, y in piece.cells:
            if not self.inside(x, y):
                return False
            if y >= 0 and self.grid[y][x] is not None:
                return False
        return True

    def lock(self, piece):
        for x, y in piece.cells:
            if y < 0:
                # piece locked above top -> game over
                self.game_over = True
            else:
                self.grid[y][x] = piece.color
        cleared = self.clear_lines()
        self.update_score(cleared)

    def clear_lines(self):
        new_grid = [row for row in self.grid if not all(cell is not None for cell in row)]
        cleared = self.rows - len(new_grid)
        for _ in range(cleared):
            new_grid.insert(0, [None]*self.cols)
        self.grid = new_grid
        self.lines += cleared
        if cleared:
            # level up every 10 lines
            self.level = 1 + (self.lines // 10)
        return cleared

    def update_score(self, cleared):
        # Standard Tetris points: 0, 40, 100, 300, 1200 times level
        points = [0, 40, 100, 300, 1200]
        if 0 <= cleared <= 4:
            self.score += points[cleared] * self.level

def draw_grid(surface):
    for x in range(COLS+1):
        pygame.draw.line(surface, GRAY, (x*CELL_SIZE, 0), (x*CELL_SIZE, HEIGHT))
    for y in range(ROWS+1):
        pygame.draw.line(surface, GRAY, (0, y*CELL_SIZE), (WIDTH, y*CELL_SIZE))

def draw_board(surface, board):
    surface.fill(BLACK)
    # draw locked blocks
    for r in range(board.rows):
        for c in range(board.cols):
            color = board.grid[r][c]
            if color:
                pygame.draw.rect(surface, color, (c*CELL_SIZE, r*CELL_SIZE, CELL_SIZE, CELL_SIZE))
                pygame.draw.rect(surface, BLACK, (c*CELL_SIZE+2, r*CELL_SIZE+2, CELL_SIZE-4, CELL_SIZE-4))
    draw_grid(surface)

def draw_piece(surface, piece):
    for x, y in piece.cells:
        # y may be negative (spawn partially above board)
        if y >= 0:
            pygame.draw.rect(surface, piece.color, (x*CELL_SIZE, y*CELL_SIZE, CELL_SIZE, CELL_SIZE))
            pygame.draw.rect(surface, BLACK, (x*CELL_SIZE+2, y*CELL_SIZE+2, CELL_SIZE-4, CELL_SIZE-4))

# Piece generator using the "7-bag" approach and a short history to avoid >2 repeats
class PieceGenerator:
    def __init__(self):
        self.bag = []
        self.history = []  # last piece ids
        self._refill_bag()

    def _refill_bag(self):
        self.bag = list(range(len(SHAPES)))
        random.shuffle(self.bag)
        # avoid creating three-in-a-row across bag boundary
        # if last two history are identical and equal to first of new bag, swap first with some different item
        if len(self.history) >= 2 and self.history[-1] == self.history[-2]:
            last = self.history[-1]
            if self.bag and self.bag[0] == last:
                for i in range(1, len(self.bag)):
                    if self.bag[i] != last:
                        self.bag[0], self.bag[i] = self.bag[i], self.bag[0]
                        break

    def next(self):
        if not self.bag:
            self._refill_bag()
        pid = self.bag.pop(0)
        # prevent creating three identical pieces in a row by picking an alternative from bag if possible
        if len(self.history) >= 2 and self.history[-1] == self.history[-2] == pid:
            for i, alt in enumerate(self.bag):
                if alt != pid:
                    pid = alt
                    self.bag.pop(i)
                    break
            # if no alternative found, keep pid (very rare)
        self.history.append(pid)
        if len(self.history) > 3:
            self.history.pop(0)
        return pid

_piece_gen = PieceGenerator()

def spawn_piece():
    shape_id = _piece_gen.next()
    shape = SHAPES[shape_id]
    w = len(shape[0])
    # center horizontally
    x = (COLS - w) // 2
    y = -len(shape)  # start above the grid so rotations fit
    return Piece(x, y, shape_id)

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH + 200, HEIGHT))
    pygame.display.set_caption("Tetris - Python")
    clock = pygame.time.Clock()
    # Use default system font for better portability, or set FONT_NAME to customize
    FONT_NAME = None  # Set to "consolas" or another font name if desired
    font = pygame.font.SysFont(FONT_NAME, FONT_SIZE)

    board = Board(ROWS, COLS)
    current = spawn_piece()
    next_piece = spawn_piece()
    fall_speed = 0.7  # seconds per row at level 1 (will be divided by level)
    fall_time = 0.0
    key_down_repeat = 0.05

    paused = False
    def hard_drop(piece):
        drop_y = piece.y
        while True:
            piece.y += 1
            if not board.valid(piece):
                piece.y -= 1
                break
        board.lock(piece)

    # main loop
    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        if board.game_over:
            paused = True
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                break
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_p:
                    paused = not paused
                if event.key == pygame.K_r:
                    board.reset()
                    current = spawn_piece()
                    next_piece = spawn_piece()
                    paused = False
                if not paused and not board.game_over:
                    if event.key == pygame.K_LEFT:
                        # move left
                        current.x -= 1
                        if not board.valid(current):
                            current.x += 1
                    elif event.key == pygame.K_RIGHT:
                        # move right
                        current.x += 1
                        if not board.valid(current):
                            current.x -= 1
                    elif event.key == pygame.K_UP:
                        # rotate with wall kicks (try multiple offsets)
                        original_shape = [row[:] for row in current.shape]
                        current.rotate()
                        kicks = [(0,0),(-1,0),(1,0),(-2,0),(2,0)]
                        for dx, dy in kicks:
                            current.x += dx
                            current.y += dy
                            if board.valid(current):
                                break
                            current.x -= dx
                            current.y -= dy
                        else:
                            # no valid kick found; revert rotation
                            current.shape = original_shape
                    elif event.key == pygame.K_DOWN:
                        # soft drop: move down one
                        current.y += 1
                        if not board.valid(current):
                            current.y -= 1
                            board.lock(current)
                            current = next_piece
                            next_piece = spawn_piece()
                    elif event.key == pygame.K_SPACE:
                        hard_drop(current)
                        current = next_piece
                        next_piece = spawn_piece()

        if not paused and not board.game_over:
            fall_time += dt
            # faster fall with level
            speed = fall_speed / board.level
            if fall_time >= speed:
                fall_time = 0.0
                current.y += 1
                if not board.valid(current):
                    current.y -= 1
                    board.lock(current)
                    current = next_piece
                    next_piece = spawn_piece()

        # draw everything
        draw_board(screen.subsurface((0,0,WIDTH,HEIGHT)), board)
        if current:
            draw_piece(screen.subsurface((0,0,WIDTH,HEIGHT)), current)

        # draw side panel
        panel = screen.subsurface((WIDTH, 0, 200, HEIGHT))
        panel.fill((25, 25, 25))
        # Next piece
        text = font.render("Next:", True, WHITE)
        panel.blit(text, (10, 10))
        # draw next piece scaled
        nx = WIDTH + 10
        ny = 40
        # draw small preview
        preview_surf = pygame.Surface((6*CELL_SIZE, 6*CELL_SIZE), pygame.SRCALPHA)
        preview_surf.fill((0,0,0,0))
        # center preview dynamically
        shape_w = len(next_piece.shape[0])
        shape_h = len(next_piece.shape)
        preview_w = 6
        preview_h = 6
        px_offset = (preview_w - shape_w) // 2
        py_offset = (preview_h - shape_h) // 2
        for r, row in enumerate(next_piece.shape):
            for c, v in enumerate(row):
                if v:
                    x = (c+px_offset) * (CELL_SIZE//2)
                    y = (r+py_offset) * (CELL_SIZE//2)
                    pygame.draw.rect(preview_surf, next_piece.color, (x, y, CELL_SIZE//2, CELL_SIZE//2))
                    pygame.draw.rect(preview_surf, BLACK, (x+1, y+1, CELL_SIZE//2-2, CELL_SIZE//2-2))
        panel.blit(preview_surf, (10, 40))

        # Stats
        sx = 10
        panel.blit(font.render(f"Score: {board.score}", True, WHITE), (sx, 140))
        panel.blit(font.render(f"Lines: {board.lines}", True, WHITE), (sx, 170))
        panel.blit(font.render(f"Level: {board.level}", True, WHITE), (sx, 200))
        panel.blit(font.render("Controls:", True, WHITE), (sx, 240))
        lines = ["← →  move", "Up     rotate", "Down   soft drop", "Space  hard drop", "P      pause", "R      restart"]
        for i, l in enumerate(lines):
            panel.blit(font.render(l, True, WHITE), (sx, 270 + i*26))

        # If game over
        if board.game_over:
            go_text = font.render("GAME OVER", True, (200,40,40))
            screen.blit(go_text, (WIDTH//2 - go_text.get_width()//2, HEIGHT//2 - 20))

        pygame.display.flip()

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()

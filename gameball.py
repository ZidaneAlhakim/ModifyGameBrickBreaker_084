import tkinter as tk
from PIL import Image, ImageTk, ImageDraw # Import ImageDraw untuk efek visual
import os # Import os untuk memeriksa keberadaan file
import math # Import math untuk perhitungan sudut pantul

# Konstanta untuk Game
PADDLE_SPEED_PER_FRAME = 6 # Ditingkatkan agar paddle terasa lebih responsif
BALL_START_SPEED = 6 
GAME_FPS = 60
UPDATE_INTERVAL = 1000 // GAME_FPS # Interval update 16ms untuk 60 FPS

class GameObject(object):
    """Kelas dasar untuk semua objek game."""
    def __init__(self, canvas, item):
        self.canvas = canvas
        self.item = item

    def get_position(self):
        return self.canvas.coords(self.item)

    def move(self, x, y):
        self.canvas.move(self.item, x, y)

    def delete(self):
        self.canvas.delete(self.item)


class Ball(GameObject):
    """Objek Bola."""
    def __init__(self, canvas, x, y):
        self.radius = 8 # Ukuran bola sedikit diperkecil
        self.direction = [1, -1]
        self.speed = BALL_START_SPEED
        # Bola: Bulan atau Bintang (Kuning Emas)
        item = canvas.create_oval(x - self.radius, y - self.radius,
                                  x + self.radius, y + self.radius,
                                  fill='#FFD700', outline='#FFA500', width=1) 
        super(Ball, self).__init__(canvas, item)

    def update(self):
        """Memperbarui posisi bola."""
        coords = self.get_position()
        width = self.canvas.winfo_width()

        # Pantulan dari dinding kiri atau kanan
        if coords[0] <= 0 or coords[2] >= width:
            self.direction[0] *= -1
        # Pantulan dari dinding atas
        if coords[1] <= 0:
            self.direction[1] *= -1

        x = self.direction[0] * self.speed
        y = self.direction[1] * self.speed
        self.move(x, y)

    def collide(self, game_objects):
        """Menangani tabrakan bola dengan objek lain."""
        coords = self.get_position()
        ball_center_x = (coords[0] + coords[2]) * 0.5
        
        for game_object in game_objects:
            if isinstance(game_object, Paddle):
                paddle_coords = game_object.get_position()
                paddle_center_x = (paddle_coords[0] + paddle_coords[2]) * 0.5
                
                # Jarak relatif pusat bola ke pusat paddle (-1.0 sampai 1.0)
                relative_hit_x = (ball_center_x - paddle_center_x) / (game_object.width / 2)
                relative_hit_x = max(-1.0, min(1.0, relative_hit_x))

                # Sudut pantulan dinamis (Maksimal 60 derajat dari vertikal)
                max_angle = math.pi / 3 
                angle = relative_hit_x * max_angle
                
                # Mengatur arah horizontal dan vertikal berdasarkan sudut
                self.direction[0] = math.sin(angle)
                self.direction[1] = -math.cos(angle)
                
                # Normalisasi untuk memastikan kecepatan tetap (speed)
                magnitude = math.sqrt(self.direction[0]**2 + self.direction[1]**2)
                self.direction[0] /= magnitude
                self.direction[1] /= magnitude
                
            elif isinstance(game_object, Brick):
                # Reverse vertical direction on any collision with a brick
                self.direction[1] *= -1
                game_object.hit()
                break # Hanya mengenai satu brick per frame

        # Jika ada tabrakan, tingkatkan sedikit kecepatan bola untuk intensitas
        if len(game_objects) > 0 and self.speed < 10:
             self.speed *= 1.05


class Paddle(GameObject):
    """Objek Paddle (pemukul)."""
    def __init__(self, canvas, x, y):
        self.width = 100
        self.height = 15
        self.ball = None
        
        # Paddle: Biru Malam (Navy)
        item = canvas.create_rectangle(x - self.width / 2,
                                       y - self.height / 2,
                                       x + self.width / 2,
                                       y + self.height / 2,
                                       fill="#191970", outline="#000080", width=2)
        
        # Tambahkan highlight (sedikit lebih terang)
        canvas.create_rectangle(x - self.width / 2 + 3,
                                y - self.height / 2 + 2,
                                x + self.width / 2 - 3,
                                y - self.height / 2 + 5,
                                fill="#4682B4", outline="", tags=canvas.itemcget(item, 'tags')) 
        
        super(Paddle, self).__init__(canvas, item)

    def set_ball(self, ball):
        self.ball = ball

    def move(self, movement):
        """Menggerakkan paddle dan bola dengan nilai movement dalam pixel/frame."""
        coords = self.get_position()
        width = self.canvas.winfo_width()
        
        # movement kini adalah nilai pixel per frame (PADDLE_SPEED_PER_FRAME)
        if coords[0] + movement >= 0 and coords[2] + movement <= width:
            super(Paddle, self).move(movement, 0)
            if self.ball is not None:
                self.ball.move(movement, 0)


class Brick(GameObject):
    """Objek Brick (Batu Bata)."""
    # Warna: Gradasi Langit (Awan/Langit Senja)
    COLORS = {1: "#ADD8E6", 2: "#B0C4DE", 3: "#D3D3D3"} # Light Blue, Light Steel Blue, Light Gray

    def __init__(self, canvas, x, y, hits):
        self.width = 75
        self.height = 25
        self.hits = hits
        color = Brick.COLORS[hits]
        
        # Membuat brick dengan outline yang jelas
        item = canvas.create_rectangle(x - self.width / 2,
                                       y - self.height / 2,
                                       x + self.width / 2,
                                       y + self.height / 2,
                                       fill=color, tags='brick', outline="black", width=2)
        
        super(Brick, self).__init__(canvas, item)

    def hit(self):
        """Menangani brick terkena bola."""
        self.hits -= 1
        if self.hits == 0:
            self.delete()
        else:
            # Mengubah warna sesuai sisa hit
            color = Brick.COLORS[self.hits]
            self.canvas.itemconfig(self.item, fill=color)


class Game(tk.Frame):
    """Kelas utama Game."""
    def __init__(self, master):
        super(Game, self).__init__(master)
        self.lives = 3
        self.width = 610
        self.height = 400
        
        # Variabel untuk melacak status tombol (Untuk Continuous Movement)
        self.left_pressed = False
        self.right_pressed = False
        
        # Inisialisasi HUD object IDs
        self.hud = None
        self.hud_shadow = None
        self.text = None # Pesan sementara (start, win, lose)

        # Tambahkan border radius (di Canvas hanya bisa dengan cara ini)
        self.canvas = tk.Canvas(self, width=self.width, height=self.height, highlightthickness=0, relief='raised')
        self.canvas.pack(pady=10, padx=10)
                
        # --- LOGIKA LATAR BELAKANG GRADASI LANGIT (BARU) ---
        self.bg_image = Image.new('RGB', (self.width, self.height), color='#1E1E3F') # Mulai dari biru gelap
        draw = ImageDraw.Draw(self.bg_image)
        
        # Membuat gradien dari biru gelap ke biru muda/senja di bagian bawah
        color1_hex = '#1E1E3F' # Biru gelap (Night Sky)
        color2_hex = '#4682B4' # Biru Laut (Steel Blue)
        
        # Fungsi bantuan untuk konversi hex ke RGB
        def hex_to_rgb(h):
            h = h.lstrip('#')
            return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
        
        r1, g1, b1 = hex_to_rgb(color1_hex)
        r2, g2, b2 = hex_to_rgb(color2_hex)
        
        for y in range(self.height):
            # Hitung perpaduan warna
            ratio = y / self.height
            r = int(r1 + (r2 - r1) * ratio)
            g = int(g1 + (g2 - g1) * ratio)
            b = int(b1 + (b2 - b1) * ratio)
            
            # Gambar garis horizontal dengan warna gradien
            draw.line((0, y, self.width, y), fill=(r, g, b))

        self.bg_photo = ImageTk.PhotoImage(self.bg_image)

        # Tempelkan gambar gradien ke canvas
        self.background_object = self.canvas.create_image(0, 0, 
                                                          image=self.bg_photo, 
                                                          anchor="nw")
        # --- AKHIR LOGIKA LATAR BELAKANG ---

        self.pack()

        self.items = {}
        self.ball = None
        self.paddle = Paddle(self.canvas, self.width / 2, 360) # Paddle sedikit lebih tinggi
        self.items[self.paddle.item] = self.paddle

        # Penempatan Bricks
        brick_spacing = 5 
        brick_width = 75
        num_bricks = 7
        start_x = (self.width - (num_bricks * brick_width + (num_bricks - 1) * brick_spacing)) / 2 + brick_width / 2

        for i in range(num_bricks):
            x = start_x + i * (brick_width + brick_spacing)
            self.add_brick(x, 40, 3) # Baris 1: 3 hit
            self.add_brick(x, 70, 2) # Baris 2: 2 hit
            self.add_brick(x, 100, 1) # Baris 3: 1 hit

        self.setup_game()
        self.canvas.focus_set()
        
        # --- BINDING BARU UNTUK CONTINUOUS MOVEMENT ---
        self.canvas.bind('<KeyPress-Left>', lambda e: self.set_key_state('left', True))
        self.canvas.bind('<KeyRelease-Left>', lambda e: self.set_key_state('left', False))
        self.canvas.bind('<KeyPress-Right>', lambda e: self.set_key_state('right', True))
        self.canvas.bind('<KeyRelease-Right>', lambda e: self.set_key_state('right', False))
        self.canvas.bind('<KeyPress-a>', lambda e: self.set_key_state('left', True))
        self.canvas.bind('<KeyRelease-a>', lambda e: self.set_key_state('left', False))
        self.canvas.bind('<KeyPress-d>', lambda e: self.set_key_state('right', True))
        self.canvas.bind('<KeyRelease-d>', lambda e: self.set_key_state('right', False))
        # --- AKHIR BINDING BARU ---

    def set_key_state(self, direction, state):
        """Mengatur status tombol yang ditekan atau dilepas."""
        if direction == 'left':
            self.left_pressed = state
        elif direction == 'right':
            self.right_pressed = state

    def setup_game(self):
        """Menyiapkan bola dan HUD."""
        # Pastikan membersihkan teks lama (Start/Lost message)
        self.canvas.delete('dynamic_text')
        
        self.add_ball()
        self.update_lives_text()
        
        # Mengganti self.text yang sudah dihapus dengan yang baru
        self.text = self.draw_text(self.width / 2, self.height / 2, 'Tekan SPASI untuk Mulai', size=25)
        self.canvas.bind('<space>', lambda _: self.start_game())

    def add_ball(self):
        """Menambahkan bola di atas paddle."""
        if self.ball is not None:
            self.ball.delete()
        
        paddle_coords = self.paddle.get_position()
        x = (paddle_coords[0] + paddle_coords[2]) * 0.5
        ball_radius = Ball(self.canvas, 0, 0).radius
        
        # Posisi bola di tengah dan tepat di atas paddle
        self.ball = Ball(self.canvas, x, paddle_coords[1] - ball_radius - 2) 
        self.paddle.set_ball(self.ball)
        self.ball.speed = 0 # Bola tidak bergerak sebelum game dimulai

    def add_brick(self, x, y, hits):
        """Menambahkan objek brick ke game."""
        brick = Brick(self.canvas, x, y, hits)
        self.items[brick.item] = brick

    def draw_text(self, x, y, text, size='40'):
        """Menggambar teks dengan bayangan untuk efek 3D. Menambahkan tag 'dynamic_text'."""
        # Menggunakan font yang simpel
        font = ('Arial', size, 'bold') 
        
        # Shadow (Bayangan tipis)
        shadow = self.canvas.create_text(x + 2, y + 2, text=text, font=font, fill="#000000", tags="dynamic_text") 
        
        # Teks utama (putih terang)
        main_text = self.canvas.create_text(x, y, text=text, font=font, fill="#FFFFFF", tags="dynamic_text")
        
        # Mengembalikan ID teks utama
        return main_text

    def update_lives_text(self):
        """Memperbarui teks jumlah nyawa."""
        text = f'Nyawa: {self.lives}'
        x_pos = 70
        y_pos = 20
        size_font = 15
        font_style = ('Arial', size_font, 'bold') # Menggunakan font simpel

        if self.hud is None:
            # Membuat teks shadow dan teks utama HANYA SEKALI
            self.hud_shadow = self.canvas.create_text(x_pos + 1, y_pos + 1, text=text, font=font_style, fill="#000000")
            # Warna teks HUD (Putih bersih)
            self.hud = self.canvas.create_text(x_pos, y_pos, text=text, font=font_style, fill="#FFFFFF") 
        else:
            # Update teks
            self.canvas.itemconfig(self.hud, text=text)
            self.canvas.itemconfig(self.hud_shadow, text=text)

    def start_game(self):
        """Memulai loop game."""
        self.canvas.unbind('<space>')
        
        # Hapus semua pesan sementara (Start text)
        self.canvas.delete('dynamic_text')
        self.text = None 
        
        self.paddle.ball = None # Bola dilepaskan
        self.ball.speed = BALL_START_SPEED # Bola mulai bergerak
        self.game_loop()

    def game_loop(self):
        """Loop utama game."""
        
        # --- HANDLE CONTINUOUS PADDLE MOVEMENT ---
        paddle_movement = 0
        if self.left_pressed and not self.right_pressed:
            paddle_movement = -PADDLE_SPEED_PER_FRAME
        elif self.right_pressed and not self.left_pressed:
            paddle_movement = PADDLE_SPEED_PER_FRAME

        if paddle_movement != 0:
            self.paddle.move(paddle_movement)
        # --- END MOVEMENT ---

        
        # 1. Cek Kekalahan (Bola jatuh)
        if self.ball.get_position()[3] >= self.height:
            self.ball.speed = 0
            self.lives -= 1
            self.update_lives_text() 
            
            # Hapus semua teks dinamis lama
            self.canvas.delete('dynamic_text')

            if self.lives < 0:
                self.draw_text(self.width / 2, self.height / 2, 'GAME OVER!', size=40)
            else:
                self.draw_text(self.width / 2, self.height / 2, 'Hilang Nyawa! Tekan SPASI', size=20)
                self.after(1000, self.setup_game) # Reset game
            return

        # 2. Cek Kemenangan (Bricks habis)
        num_bricks = len(self.canvas.find_withtag('brick'))
        if num_bricks == 0:
            self.ball.speed = 0
            # Hapus semua teks dinamis lama
            self.canvas.delete('dynamic_text')
            self.draw_text(self.width / 2, self.height / 2, 'ANDA MENANG!', size=40)
            return

        # 3. Update dan Collision
        self.check_collisions()
        self.ball.update()

        # Lanjutkan game loop
        self.after(UPDATE_INTERVAL, self.game_loop) # Update 60 FPS


    def check_collisions(self):
        """Memeriksa tabrakan bola dengan objek lain."""
        ball_coords = self.ball.get_position()
        items = self.canvas.find_overlapping(*ball_coords)
        objects = [self.items[x] for x in items if x in self.items]

        # Filter: hanya objek Paddle dan Brick yang valid untuk tabrakan
        valid_objects = [obj for obj in objects if isinstance(obj, Paddle) or isinstance(obj, Brick)]

        if valid_objects:
            self.ball.collide(valid_objects)


if __name__ == '__main__':
    root = tk.Tk()
    root.title('Break those Bricks!')
    game = Game(root)
    game.mainloop()
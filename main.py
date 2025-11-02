# -*- coding: utf-8 -*-
"""
Clock of Clocks (The Definitive Media Dashboard)

This final, corrected version creates a highly aesthetic, performant, and feature-rich
system dashboard with an integrated music player. The code has been meticulously
rewritten for maximum readability, stability, and performance, fixing all previous bugs.
"""

import tkinter as tk
from tkinter import font
import time
import math
import threading
import pyautogui
import random
import os
from collections import deque

# --- Attempt to import required libraries ---
try:
    import psutil
    import cpuinfo
    import pygame
except ImportError:
    print("Required libraries not found. Please run:")
    print("pip install psutil py-cpuinfo pygame")
    exit()

# ======================================================================================
# --- SECTION 1: CONFIGURATION & AESTHETICS ---
# ======================================================================================

# --- Rhythm and Animation ---
TIME_REVEAL_INTERVAL_SECONDS = 60
ANIMATION_DURATION_MS = TIME_REVEAL_INTERVAL_SECONDS * 1000
FRAME_INTERVAL_MS = 1 # Tuned for ~30 FPS for optimal performance

# --- Watchdog Configuration ---
WATCHDOG_UPDATE_SECONDS = 50 # Scan for processes less often to save resources
WATCHDOG_CPU_THRESHOLD = 200.0
WATCHDOG_MEM_THRESHOLD = 5000

# --- Colors, Spacing, and Resolution ---

BG_COLOR="#2c2c2c"

CLOCK_FACE_COLOR="#3a3a3a"

HAND_COLOR="#f0f0f0"

INACTIVE_HAND_COLOR="#6a6a6a"

AM_PM_COLOR="#cccccc"

PANEL_TEXT_COLOR="#cccccc"

CPU_GRAPH_COLOR="#87ceeb"

GPU_GRAPH_COLOR="#90ee90"

PROGRESS_BAR_COLOR="#5a5a5a"

PROGRESS_FILL_COLOR="#87ceeb"

ALERT_TEXT_COLOR="#ff6347"

MUSIC_PLAYER_BG="#222222"

LISTBOX_BG="#333333"

LISTBOX_FG="#dddddd"

DIGIT_GROUP_SPACING=60

INNER_DIGIT_SPACING=30

CLOCK_PADDING=2

DIGIT_ROWS=10

DIGIT_COLS=8

# ======================================================================================
# --- SECTION 2: BACKGROUND UTILITIES (Hardware & Music) ---
# ======================================================================================
class HardwareMonitor:
    """Runs in a separate thread to gather system stats safely and robustly."""
    def __init__(self):
        self.cpu_name = cpuinfo.get_cpu_info().get('brand_raw', 'CPU')
        self.gpu_name = "GPU"
        self._nvml_handle = None
        try:
            from pynvml import nvmlInit, nvmlDeviceGetHandleByIndex, nvmlDeviceGetName
            nvmlInit()
            self._nvml_handle = nvmlDeviceGetHandleByIndex(0)
            self.gpu_name = nvmlDeviceGetName(self._nvml_handle)
        except Exception:
            self.gpu_name = "NVIDIA GPU not found"
        
        self.cpu_usage, self.ram_usage = 0.0, 0.0
        self.gpu_usage, self.cpu_temp, self.gpu_temp = 0, "N/A", "N/A"
        
        graph_len = 120
        self.cpu_temp_history = deque([0]*graph_len, maxlen=graph_len)
        self.gpu_temp_history = deque([0]*graph_len, maxlen=graph_len)
        self.high_cpu_processes, self.high_mem_processes = "", ""
        
    def _update_core_stats(self):
        """Helper to update main hardware stats every second."""
        while True:
            self.cpu_usage = psutil.cpu_percent()
            self.ram_usage = psutil.virtual_memory().percent
            try:
                temps = psutil.sensors_temperatures()
                self.cpu_temp = temps.get('coretemp', [type('', (), {'current': "N/A"})()])[0].current
            except AttributeError:
                self.cpu_temp = "N/A"
            self.cpu_temp_history.append(self.cpu_temp if isinstance(self.cpu_temp, (int, float)) else 0)
            
            if self._nvml_handle:
                try:
                    from pynvml import nvmlDeviceGetTemperature, NVML_TEMPERATURE_GPU, nvmlDeviceGetUtilizationRates
                    self.gpu_temp = nvmlDeviceGetTemperature(self._nvml_handle, NVML_TEMPERATURE_GPU)
                    self.gpu_usage = nvmlDeviceGetUtilizationRates(self._nvml_handle).gpu
                except Exception:
                    self.gpu_temp, self.gpu_usage = "N/A", 0
            self.gpu_temp_history.append(self.gpu_temp if isinstance(self.gpu_temp, (int, float)) else 0)
            time.sleep(1)

    def _update_watchdog(self):
        """Helper to find high-resource processes."""
        while True:
            cpu_procs, mem_procs = [], []
            ignore_list = ['svchost.exe', 'RuntimeBroker.exe', 'System', 'Registry', 'Idle']
            for proc in psutil.process_iter(['name', 'cpu_percent', 'memory_info']):
                try:
                    if proc.info['name'] in ignore_list or proc.info['name'] == '': continue
                    if proc.info['cpu_percent'] > WATCHDOG_CPU_THRESHOLD:
                        cpu_procs.append(f"  - {proc.info['name']} ({proc.info['cpu_percent']:.1f}%)")
                    mem_mb = proc.info['memory_info'].rss / (1024*1024)
                    if mem_mb > WATCHDOG_MEM_THRESHOLD:
                        mem_procs.append(f"  - {proc.info['name']} ({int(mem_mb)} MB)")
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            self.high_cpu_processes = "\n".join(sorted(cpu_procs))
            self.high_mem_processes = "\n".join(sorted(mem_procs))
            time.sleep(WATCHDOG_UPDATE_SECONDS)

    def start_monitoring(self):
        """Starts all monitoring tasks in separate threads."""
        core_thread = threading.Thread(target=self._update_core_stats, daemon=True)
        watchdog_thread = threading.Thread(target=self._update_watchdog, daemon=True)
        core_thread.start()
        watchdog_thread.start()

class MusicPlayer:
    """Manages music discovery, playback, and state."""
    def __init__(self):
        pygame.init(); pygame.mixer.init()
        self.playlist = []; self.current_track_index = 0; self.is_playing = False
        self.currently_playing_song = "Nothing Playing"
        self._scan_music_folder()

    def _scan_music_folder(self):
        music_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music")
        if not os.path.exists(music_dir):
            self.currently_playing_song = "No 'music' folder found"
            return
        
        supported = ('.mp3', '.flac', '.wav', '.ogg')
        for filename in os.listdir(music_dir):
            if filename.endswith(supported):
                self.playlist.append(os.path.join(music_dir, filename))
        if not self.playlist: self.currently_playing_song = "No music files found"

    def play(self, track_index=None):
        if not self.playlist: return
        if track_index is not None: self.current_track_index = track_index
        pygame.mixer.music.load(self.playlist[self.current_track_index])
        pygame.mixer.music.play(); self.is_playing = True
        self.currently_playing_song = os.path.basename(self.playlist[self.current_track_index])

    def toggle_play_pause(self):
        if not self.playlist: return
        if self.is_playing:
            pygame.mixer.music.pause()
            self.is_playing = False
        else:
            if not pygame.mixer.music.get_busy(): self.play(self.current_track_index)
            else: pygame.mixer.music.unpause()
            self.is_playing = True

    def next_track(self):
        if not self.playlist: return
        self.current_track_index = (self.current_track_index + 1) % len(self.playlist)
        self.play(self.current_track_index)

    def prev_track(self):
        if not self.playlist: return
        self.current_track_index = (self.current_track_index - 1) % len(self.playlist)
        self.play(self.current_track_index)


# ======================================================================================
# --- SECTION 3: CORE CLOCK LOGIC & DATA ---
# ======================================================================================
SEGMENTS={' ': (135, 135),'|': (0, 180),'-': (90, 270),'┌': (90, 180),'┐': (180, 270),'└': (0, 90),'┘': (0, 270),}
DIGIT_MAP={'0':(" ┌----┐ "," |    | "," |    | "," |    | "," |    | "," |    | "," |    | "," |    | "," |    | "," └----┘ "),'1':(" ┌---┐  "," |   |  ","     |  ","     |  ","     |  ","     |  ","     |  ","     |  ","     |  ","   --┘--",),'2':(" ┌----┐ ","      | ","      | ","      | "," ┌----┘ "," |      "," |      "," |      "," |      "," └----┐ "),'3':(" ┌----┐ ","      | ","      | ","   ---┘ ","      | ","      | ","      | ","      | ","      | "," └----┘ "),'4':(" |    | "," |    | "," |    | "," |    | "," └----┐ ","      | ","      | ","      | ","      | ","      | "),'5':(" ┌----┐ "," |      "," |      "," |      "," └----┐ ","      | ","      | ","      | ","      | "," └----┘ "),'6':(" ┌----┐ "," |      "," |      "," |      "," └----┐ "," |    | "," |    | "," |    | "," |    | "," └----┘ "),'7':(" ┌----┐ ","      | ","      | ","      | ","      | ","      | ","      | ","      | ","      | ","      | "),'8':(" ┌----┐ "," |    | "," |    | "," |    | "," └-┌--┘ "," ┌-┘--┐ "," |    | "," |    | "," |    | "," └----┘ "),'9':(" ┌----┐ "," |    | "," |    | "," |    | "," └----┘ ","      | ","      | ","      | ","      | "," └----┘ "),}
def ease_in_out_cosine(p): return (1 - math.cos(p * math.pi)) / 2
def interpolate_angle(s, e, p): d=(e-s+180)%360-180; return(s+d*p)%360
def hex_to_rgb(hex_c): hex_c=hex_c.lstrip('#'); return tuple(int(hex_c[i:i+2],16) for i in(0,2,4))
def interpolate_color(s_rgb,e_rgb,p):r,g,b=int(s_rgb[0]+(e_rgb[0]-s_rgb[0])*p),int(s_rgb[1]+(e_rgb[1]-s_rgb[1])*p),int(s_rgb[2]+(e_rgb[2]-s_rgb[2])*p);return f"#{r:02x}{g:02x}{b:02x}"

# ======================================================================================
# --- SECTION 4: THE MAIN APPLICATION CLASS (PERFORMANT & READABLE) ---
# ======================================================================================
class ClockOfClocksDashboard(tk.Tk):
    """The main application class, orchestrating all UI and animation."""
    def __init__(self, monitor, player):
        super().__init__()
        self.monitor, self.player = monitor, player
        self.title("Clock of Clocks - Media Dashboard"); self.configure(bg=BG_COLOR); self.geometry("2100x900")
        
        self.canvases_grid, self.clock_size = [], 0; self.animation_start_time = 0
        self.start_angles, self.target_angles = None, None
        self.start_colors_rgb, self.target_colors_rgb = None, None
        self.last_drawn_pixel_positions = None
        
        self._create_and_layout_widgets()
        self.bind("<Configure>", self._on_resize)
        
        self._initialize_animation_state()
        self._start_new_animation_cycle()
        
        self._update_ampm_label(); self._update_dashboard_display();
        self._update_music_player_display(); self._check_if_song_ended()

    def _create_and_layout_widgets(self):
        """Creates and arranges all GUI elements in a clear, multi-line format."""
        # Main layout frames
        self.left_panel_frame = tk.Frame(self, bg=BG_COLOR, width=300)
        self.left_panel_frame.pack(side="left", fill="y", padx=20, pady=20)
        self.left_panel_frame.pack_propagate(False)

        self.center_frame = tk.Frame(self, bg=BG_COLOR)
        self.center_frame.pack(side="left", fill="both", expand=True)
        
        self.right_panel_frame = tk.Frame(self, bg=MUSIC_PLAYER_BG, width=300)
        self.right_panel_frame.pack(side="right", fill="y", padx=(0, 20), pady=20)
        self.right_panel_frame.pack_propagate(False)
        
        self.graph_frame = tk.Frame(self, bg=BG_COLOR, height=120)
        self.graph_frame.pack(side="bottom", fill="x", padx=20, pady=10)
        self.graph_frame.pack_propagate(False)
        
        font_big_bold, font_small, font_alert_bold = ("Segoe UI", 14, "bold"), ("Segoe UI", 10), ("Segoe UI", 12, "bold")

        # --- Left Panel Widgets ---
        tk.Label(self.left_panel_frame,text=self.monitor.cpu_name,font=font_big_bold,bg=BG_COLOR,fg=HAND_COLOR,wraplength=280,justify="left").pack(pady=(10,15),anchor="w")
        self.cpu_usage_label=tk.Label(self.left_panel_frame,text="...",font=font_small,bg=BG_COLOR,fg=PANEL_TEXT_COLOR,justify="left");self.cpu_usage_label.pack(anchor="w",padx=10)
        self.ram_usage_label=tk.Label(self.left_panel_frame,text="...",font=font_small,bg=BG_COLOR,fg=PANEL_TEXT_COLOR,justify="left");self.ram_usage_label.pack(anchor="w",padx=10,pady=(5,0))
        self.ram_bar=tk.Canvas(self.left_panel_frame,width=280,height=8,bg=PROGRESS_BAR_COLOR,highlightthickness=0);self.ram_bar.pack(pady=(2,20),padx=10,anchor="w")
        tk.Frame(self.left_panel_frame,height=2,bg=PROGRESS_BAR_COLOR,bd=0).pack(fill="x",pady=20)
        tk.Label(self.left_panel_frame,text=self.monitor.gpu_name,font=font_big_bold,bg=BG_COLOR,fg=HAND_COLOR,wraplength=280,justify="left").pack(pady=(10,15),anchor="w")
        self.gpu_usage_label=tk.Label(self.left_panel_frame,text="...",font=font_small,bg=BG_COLOR,fg=PANEL_TEXT_COLOR,justify="left");self.gpu_usage_label.pack(anchor="w",padx=10)
        self.gpu_temp_label=tk.Label(self.left_panel_frame,text="...",font=font_small,bg=BG_COLOR,fg=PANEL_TEXT_COLOR,justify="left");self.gpu_temp_label.pack(anchor="w",padx=10,pady=5)
        tk.Frame(self.left_panel_frame,height=2,bg=PROGRESS_BAR_COLOR,bd=0).pack(fill="x",pady=20)
        tk.Label(self.left_panel_frame,text="High Resource Usage:",font=font_alert_bold,bg=BG_COLOR,fg=ALERT_TEXT_COLOR,justify="left").pack(anchor="w")
        self.watchdog_cpu_label=tk.Label(self.left_panel_frame,text="",font=font_small,bg=BG_COLOR,fg=PANEL_TEXT_COLOR,justify="left");self.watchdog_cpu_label.pack(anchor="w",padx=10,pady=(5,0))
        self.watchdog_mem_label=tk.Label(self.left_panel_frame,text="",font=font_small,bg=BG_COLOR,fg=PANEL_TEXT_COLOR,justify="left");self.watchdog_mem_label.pack(anchor="w",padx=10,pady=(5,0))
        
        # --- Graph and Clock Widgets ---
        self.graph_canvas=tk.Canvas(self.graph_frame,bg=CLOCK_FACE_COLOR,highlightthickness=0);self.graph_canvas.pack(fill="both",expand=True)
        self.clock_container=tk.Frame(self.center_frame,bg=BG_COLOR);self.clock_container.pack(expand=True)
        digit_frames=[tk.Frame(self.clock_container,bg=BG_COLOR) for _ in range(6)]
        layout_opts=[({},),({'padx':(INNER_DIGIT_SPACING,0)},),({'padx':(DIGIT_GROUP_SPACING,0)},),({'padx':(INNER_DIGIT_SPACING,0)},),({'padx':(DIGIT_GROUP_SPACING,0)},),({'padx':(INNER_DIGIT_SPACING,0)},)]
        for frame, (options,) in zip(digit_frames,layout_opts): frame.pack(side="left",**options)
        for frame in digit_frames:
            canvases = [[tk.Canvas(frame,bg=BG_COLOR,highlightthickness=0)for _ in range(DIGIT_COLS)]for _ in range(DIGIT_ROWS)]
            for r, row in enumerate(canvases):
                for c, canvas in enumerate(row):
                    canvas.grid(row=r,column=c,padx=CLOCK_PADDING,pady=CLOCK_PADDING)
            self.canvases_grid.append(canvases)
        self.ampm_label=tk.Label(self.center_frame,text="",bg=BG_COLOR,fg=AM_PM_COLOR,font=("Segoe UI",24,"bold"));self.ampm_label.pack(pady=(10,20))

        # --- Music Player Widgets ---
        np_frame=tk.Frame(self.right_panel_frame,bg=MUSIC_PLAYER_BG);np_frame.pack(fill="x",pady=10)
        tk.Label(np_frame,text="Now Playing:",font=font_small,bg=MUSIC_PLAYER_BG,fg=PANEL_TEXT_COLOR).pack(anchor="w",padx=10)
        self.now_playing_label=tk.Label(np_frame,text="...",font=font_alert_bold,bg=MUSIC_PLAYER_BG,fg=HAND_COLOR,wraplength=280,justify="left");self.now_playing_label.pack(anchor="w",padx=10,pady=5)
        listbox_frame=tk.Frame(self.right_panel_frame);listbox_frame.pack(fill="both",expand=True,padx=10,pady=10)
        self.playlist_box=tk.Listbox(listbox_frame,bg=LISTBOX_BG,fg=LISTBOX_FG,selectbackground=CPU_GRAPH_COLOR,activestyle='none',bd=0,highlightthickness=0);self.playlist_box.pack(side="left",fill="both",expand=True)
        for song_path in self.player.playlist: self.playlist_box.insert(tk.END, os.path.basename(song_path))
        self.playlist_box.bind("<Double-1>",self.on_playlist_double_click)
        controls_frame=tk.Frame(self.right_panel_frame,bg=MUSIC_PLAYER_BG);controls_frame.pack(fill="x",pady=10)
        btn_font=("Segoe UI",12,"bold");
        tk.Button(controls_frame,text="<",command=self.player.prev_track,font=btn_font,bg=LISTBOX_BG,fg=HAND_COLOR,relief='flat').pack(side="left",expand=True)
        self.play_pause_button=tk.Button(controls_frame,text=">",command=self.player.toggle_play_pause,font=btn_font,bg=LISTBOX_BG,fg=HAND_COLOR,relief='flat');self.play_pause_button.pack(side="left",expand=True)
        tk.Button(controls_frame,text=">",command=self.player.next_track,font=btn_font,bg=LISTBOX_BG,fg=HAND_COLOR,relief='flat').pack(side="left",expand=True)

    def on_playlist_double_click(self,event):
        if self.playlist_box.curselection(): self.player.play(self.playlist_box.curselection()[0])

    def _update_dashboard_display(self):
        cpu_t=f"{int(self.monitor.cpu_temp)}°C" if isinstance(self.monitor.cpu_temp,(int,float))else self.monitor.cpu_temp; gpu_t=f"{int(self.monitor.gpu_temp)}°C" if isinstance(self.monitor.gpu_temp,(int,float))else self.monitor.gpu_temp
        self.cpu_usage_label.config(text=f"CPU Usage: {self.monitor.cpu_usage:.1f}% (Temp: {cpu_t})");self.ram_usage_label.config(text=f"RAM Usage: {self.monitor.ram_usage:.1f}%");self.gpu_usage_label.config(text=f"GPU Usage: {int(self.monitor.gpu_usage)}%");self.gpu_temp_label.config(text=f"GPU Temp: {gpu_t}")
        self.ram_bar.delete("all");self.ram_bar.create_rectangle(0,0,280*(self.monitor.ram_usage/100.0),8,fill=PROGRESS_FILL_COLOR,outline="")
        cpu_txt="CPU:\n"+self.monitor.high_cpu_processes if self.monitor.high_cpu_processes else "";self.watchdog_cpu_label.config(text=cpu_txt);mem_txt="Memory:\n"+self.monitor.high_mem_processes if self.monitor.high_mem_processes else "";self.watchdog_mem_label.config(text=mem_txt)
        self._draw_graph();self.after(1000,self._update_dashboard_display)
        
    def _update_music_player_display(self):
        self.now_playing_label.config(text=self.player.currently_playing_song); self.play_pause_button.config(text="||" if self.player.is_playing else ">")
        if self.player.is_playing:self.playlist_box.selection_clear(0,tk.END); self.playlist_box.selection_set(self.player.current_track_index)
        self.after(500, self._update_music_player_display)

    def _check_if_song_ended(self):
        if self.player.is_playing and not pygame.mixer.music.get_busy():self.player.next_track()
        self.after(1000, self._check_if_song_ended)

    def _draw_graph(self):
        self.graph_canvas.delete("all");w,h=self.graph_canvas.winfo_width(),self.graph_canvas.winfo_height()
        if w<10 or h<10: return
        def get_coords(data): p=[]; [p.extend([i/(len(data)-1)*w,h-(min(t,100)/100)*h]) for i,t in enumerate(data) if isinstance(t, (int,float))]; return p
        cpu_p,gpu_p=get_coords(self.monitor.cpu_temp_history),get_coords(self.monitor.gpu_temp_history)
        if len(cpu_p)>2: self.graph_canvas.create_line(cpu_p,fill=CPU_GRAPH_COLOR,width=2)
        if len(gpu_p)>2: self.graph_canvas.create_line(gpu_p,fill=GPU_GRAPH_COLOR,width=2)
        
    def _on_resize(self,event):
        w,h=self.center_frame.winfo_width(),self.center_frame.winfo_height()
        w_pc,h_pc=w/((DIGIT_COLS*6)+40),h/(DIGIT_ROWS+5)
        new_size=int(min(w_pc,h_pc))
        if new_size<8 or new_size==self.clock_size: return
        self.clock_size=new_size
        for group in self.canvases_grid:
            for row in group:
                for canvas in row: canvas.config(width=self.clock_size,height=self.clock_size)
        self.ampm_label.config(font=("Segoe UI",max(12,int(self.clock_size*1.5)),"bold"))
        self.last_drawn_pixel_positions = None
        
    def _initialize_animation_state(self):
        self.start_angles = self._generate_random_angles()
        self.start_colors_rgb = self._generate_color_grid(is_active=False)
        future_time = time.time() + TIME_REVEAL_INTERVAL_SECONDS
        self.target_angles, self.target_colors_rgb = self._calculate_target_state_for_time_str(time.strftime("%I%M%S", time.localtime(future_time)))

    def _start_new_animation_cycle(self):
        self.start_angles, self.start_colors_rgb = self.target_angles, self.target_colors_rgb
        future_time = time.time() + TIME_REVEAL_INTERVAL_SECONDS
        self.target_angles, self.target_colors_rgb = self._calculate_target_state_for_time_str(time.strftime("%I%M%S", time.localtime(future_time)))
        self.animation_start_time = time.time()
        self._run_animation_frame()

    def _run_animation_frame(self):
        elapsed = time.time() - self.animation_start_time
        linear_p = min(elapsed / (ANIMATION_DURATION_MS / 1000.0), 1.0)
        eased_p = ease_in_out_cosine(linear_p)
        frame_a, frame_c, new_pixel_pos = self._calculate_current_frame_state(eased_p)
        self._update_all_clocks(frame_a, frame_c, new_pixel_pos)
        self.after(FRAME_INTERVAL_MS, self._run_animation_frame) if linear_p < 1.0 else self._start_new_animation_cycle()
        
    def _calculate_target_state_for_time_str(self, time_str):
        angles, colors_rgb = [], []
        active_rgb, inactive_rgb = hex_to_rgb(HAND_COLOR), hex_to_rgb(INACTIVE_HAND_COLOR)
        for char in time_str:
            pattern = DIGIT_MAP.get(char, DIGIT_MAP['0'])
            angles.append([[SEGMENTS.get(pattern[r][c], SEGMENTS[' ']) for c in range(DIGIT_COLS)] for r in range(DIGIT_ROWS)])
            colors_rgb.append([[(active_rgb if pattern[r][c] != ' ' else inactive_rgb) for c in range(DIGIT_COLS)] for r in range(DIGIT_ROWS)])
        return angles, colors_rgb

    def _calculate_current_frame_state(self, progress):
        frame_angles, frame_colors, pixel_positions = [], [], []
        center = self.clock_size / 2
        if center == 0: return None, None, None
        for i in range(6):
            digit_a, digit_c, digit_p = [], [], []
            for r in range(DIGIT_ROWS):
                row_a, row_c, row_p = [], [], []
                for c in range(DIGIT_COLS):
                    s_a1, s_a2 = self.start_angles[i][r][c]; t_a1, t_a2 = self.target_angles[i][r][c]
                    i_a1, i_a2 = interpolate_angle(s_a1, t_a1, progress), interpolate_angle(s_a2, t_a2, progress)
                    row_a.append((i_a1, i_a2))
                    row_c.append(interpolate_color(self.start_colors_rgb[i][r][c], self.target_colors_rgb[i][r][c], progress))
                    rad1 = math.radians(i_a1-90); x1=int(center+center*math.cos(rad1)); y1=int(center+center*math.sin(rad1))
                    rad2 = math.radians(i_a2-90); x2=int(center+center*math.cos(rad2)); y2=int(center+center*math.sin(rad2))
                    row_p.append((x1, y1, x2, y2))
                digit_a.append(row_a); digit_c.append(row_c); digit_p.append(row_p)
            frame_angles.append(digit_a); frame_colors.append(digit_c); pixel_positions.append(digit_p)
        return frame_angles, frame_colors, pixel_positions

    def _update_all_clocks(self, angles_grid, colors_grid, pixel_positions_grid):
        if pixel_positions_grid is None: return
        if self.last_drawn_pixel_positions is None:
            self.last_drawn_pixel_positions = [[[(0,0,0,0) for _ in range(DIGIT_COLS)] for _ in range(DIGIT_ROWS)] for _ in range(6)]
        for i, canvases_digit in enumerate(self.canvases_grid):
            for r, canvases_row in enumerate(canvases_digit):
                for c, canvas in enumerate(canvases_row):
                    if self.last_drawn_pixel_positions[i][r][c] != pixel_positions_grid[i][r][c]:
                        self._draw_one_clock(canvas, angles_grid[i][r][c], self.clock_size, colors_grid[i][r][c])
                        self.last_drawn_pixel_positions[i][r][c] = pixel_positions_grid[i][r][c]

    def _draw_one_clock(self, canvas, angles, size, hand_color):
        canvas.delete("all"); center = size / 2
        canvas.create_oval(2, 2, size - 2, size - 2, fill=CLOCK_FACE_COLOR, outline="")
        if angles:
            for angle in angles:
                rad = math.radians(angle-90)
                end_x, end_y = center+center*math.cos(rad), center+center*math.sin(rad)
                canvas.create_line(center,center,end_x,end_y,fill=hand_color,width=max(2,size/10))
                
    def _generate_random_angles(self):return[[[tuple(random.uniform(0,360) for _ in range(2)) for _ in range(DIGIT_COLS)] for _ in range(DIGIT_ROWS)] for _ in range(6)]
    def _generate_color_grid(self,is_active):rgb_color = hex_to_rgb(HAND_COLOR if is_active else INACTIVE_HAND_COLOR); return [[[rgb_color for _ in range(DIGIT_COLS)] for _ in range(DIGIT_ROWS)] for _ in range(6)]
    def _update_ampm_label(self):text=time.strftime("%p"); (self.ampm_label.cget("text")!=text) and self.ampm_label.config(text=text); self.after(1000,self._update_ampm_label)

# ======================================================================================
# --- SECTION 5: UTILITIES & EXECUTION ---
# ======================================================================================
def prevent_computer_sleep():
    while True: 
        time.sleep(120)
        pyautogui.press('shift')
        """
        pyautogui.press('a')
        pyautogui.press('b')
        pyautogui.press('c')
        pyautogui.press('d')
        pyautogui.press('e')
        pyautogui.press('f')
        pyautogui.press('g')
        pyautogui.press('h')
        pyautogui.press('i')
        pyautogui.press('j')
        pyautogui.press('k')
        pyautogui.press('l')
        pyautogui.press('m')
        pyautogui.press('n')
        pyautogui.press('o')
        pyautogui.press('p')
        pyautogui.press('q')
        pyautogui.press('r')
        pyautogui.press('s')
        pyautogui.press('t')
        pyautogui.press('u')
        pyautogui.press('v')
        pyautogui.press('w')
        pyautogui.press('x')
        pyautogui.press('y')
        pyautogui.press('z')
        """
if __name__ == "__main__":
    hw_monitor = HardwareMonitor(); music_player = MusicPlayer()
    hw_monitor.start_monitoring()
    sleep_thread=threading.Thread(target=prevent_computer_sleep,daemon=True); sleep_thread.start()
    app = ClockOfClocksDashboard(hw_monitor, music_player); app.mainloop()
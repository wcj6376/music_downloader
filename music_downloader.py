#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# version 3.0.3 - 修复播放功能 + 视频窗口默认隐藏

import os
import sys
import time
import re
import json
import struct
import requests
import urllib3
import random
import logging
from urllib.parse import urlparse
from urllib3.exceptions import InsecureRequestWarning

urllib3.disable_warnings(InsecureRequestWarning)

os.environ["QT_LOGGING_RULES"] = "qt.multimedia.*=false"
logging.getLogger('PyQt6').setLevel(logging.ERROR)

class StderrFilter:
    def __init__(self):
        self.original = sys.stderr
    def write(self, text):
        if "Could not update timestamps for skipped samples" not in text:
            self.original.write(text)
    def flush(self):
        self.original.flush()

sys.stderr = StderrFilter()

from PyQt6.QtGui import QFont, QIcon, QAction
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QUrl, QTimer
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QLabel, QLineEdit, QPushButton, QListWidget, QListWidgetItem,
                             QProgressBar, QFileDialog, QMessageBox,
                             QStatusBar, QCheckBox, QComboBox, QFrame, QGroupBox,
                             QSlider, QSplitter, QScrollArea)
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QVideoWidget

from bs4 import BeautifulSoup
from requests import Session

try:
    from mutagen.mp3 import MP3
    from mutagen.mp4 import MP4
    from mutagen.flac import FLAC
    MUTAGEN_OK = True
except ImportError:
    MUTAGEN_OK = False

BASE_URL = "http://www.22a5.com"
API_URL = f"{BASE_URL}/js/play.php"

# ========== 主题配色 ==========
THEMES = {
    "深空暗夜": {
        "bg_main": "#1a1a2e", "bg_card": "#2d2d44", "bg_input": "#2d2d44",
        "border": "#3d3d5c", "text": "#e0e0e0", "text_secondary": "#6c6c8a",
        "accent": "#00d9ff", "accent_hover": "#00e5ff", "danger": "#ff6b6b",
        "success": "#00d9ff", "progress_bg": "#2d2d44",
    },
    "浅色清新": {
        "bg_main": "#f5f7fa", "bg_card": "#ffffff", "bg_input": "#ffffff",
        "border": "#e0e0e0", "text": "#333333", "text_secondary": "#888888",
        "accent": "#4a90e2", "accent_hover": "#5ba0f2", "danger": "#e74c3c",
        "success": "#4a90e2", "progress_bg": "#e0e0e0",
    },
    "暖阳橙光": {
        "bg_main": "#fef9e8", "bg_card": "#ffffff", "bg_input": "#ffffff",
        "border": "#f0dcc0", "text": "#5a4a3a", "text_secondary": "#a09080",
        "accent": "#e87c3e", "accent_hover": "#f08c4e", "danger": "#e87c3e",
        "success": "#e87c3e", "progress_bg": "#f0e0d0",
    },
    "薄荷绿意": {
        "bg_main": "#e8f5e9", "bg_card": "#ffffff", "bg_input": "#ffffff",
        "border": "#c8e6c9", "text": "#2e5c2e", "text_secondary": "#7cb342",
        "accent": "#4caf50", "accent_hover": "#66bb6a", "danger": "#ef5350",
        "success": "#4caf50", "progress_bg": "#c8e6c9",
    },
    "樱花粉嫩": {
        "bg_main": "#fce4ec", "bg_card": "#ffffff", "bg_input": "#ffffff",
        "border": "#f8bbd0", "text": "#6a1b2a", "text_secondary": "#e91e63",
        "accent": "#e91e63", "accent_hover": "#f06292", "danger": "#f44336",
        "success": "#e91e63", "progress_bg": "#f8bbd0",
    },
    "星际紫韵": {
        "bg_main": "#1a0b2e", "bg_card": "#2d1b4e", "bg_input": "#2d1b4e",
        "border": "#4a2b6e", "text": "#e0d0ff", "text_secondary": "#9b7bcb",
        "accent": "#9b59b6", "accent_hover": "#af7ac5", "danger": "#ff6b6b",
        "success": "#9b59b6", "progress_bg": "#2d1b4e",
    },
}

def apply_theme(app, theme_name):
    theme = THEMES.get(theme_name, THEMES["薄荷绿意"])
    style = f"""
    QMainWindow, QWidget {{ background-color: {theme["bg_main"]}; font-family: "Microsoft YaHei"; }}
    QLabel {{ color: {theme["text"]}; font-size: 12px; }}
    QLineEdit {{
        background-color: {theme["bg_input"]}; border: 1px solid {theme["border"]};
        border-radius: 6px; padding: 6px 10px; color: {theme["text"]}; font-size: 12px;
    }}
    QPushButton {{
        background-color: {theme["bg_card"]}; border: 1px solid {theme["border"]};
        border-radius: 6px; padding: 5px 12px; color: {theme["text"]}; font-size: 12px;
        min-width: 50px;
    }}
    QPushButton:hover {{ background-color: {theme["border"]}; }}
    QPushButton[level="primary"] {{ background-color: {theme["accent"]}; border: none; color: white; }}
    QPushButton[level="danger"] {{ border: 1px solid {theme["danger"]}; color: {theme["danger"]}; }}
    QPushButton[level="success"] {{ border: 1px solid {theme["success"]}; color: {theme["success"]}; }}
    QListWidget {{
        background-color: {theme["bg_card"]}; border: 1px solid {theme["border"]};
        border-radius: 8px; padding: 5px; color: {theme["text"]}; font-size: 12px;
    }}
    QListWidget::item {{ padding: 6px; border-radius: 4px; }}
    QListWidget::item:selected {{ background-color: {theme["accent"]}; color: white; }}
    QProgressBar {{
        border: none; border-radius: 8px; background-color: {theme["progress_bg"]};
        text-align: center; height: 18px;
    }}
    QProgressBar::chunk {{ background-color: {theme["accent"]}; border-radius: 8px; }}
    QSlider::groove:horizontal {{ height: 3px; background: {theme["border"]}; border-radius: 2px; }}
    QSlider::handle:horizontal {{
        background: {theme["accent"]}; width: 10px; height: 10px; margin: -4px 0; border-radius: 5px;
    }}
    QComboBox {{
        background-color: {theme["bg_input"]}; border: 1px solid {theme["border"]};
        border-radius: 6px; padding: 5px 8px; color: {theme["text"]}; min-width: 60px;
    }}
    QCheckBox {{ color: {theme["text"]}; spacing: 6px; }}
    QStatusBar {{ background-color: {theme["bg_main"]}; color: {theme["text_secondary"]}; }}
    QMenuBar {{ background-color: {theme["bg_main"]}; color: {theme["text"]}; }}
    """
    app.setStyleSheet(style)


def clean_filename(name):
    name = re.sub(r'\[[^\]]*\]', '', name)
    name = re.sub(r'\([^)]*\)', '', name)
    name = re.sub(r'\s+', ' ', name)
    return name.strip() or name


def format_file_size(size):
    if size < 1024:
        return f"{size}B"
    elif size < 1024 * 1024:
        return f"{size / 1024:.1f}KB"
    elif size < 1024 * 1024 * 1024:
        return f"{size / (1024 * 1024):.1f}MB"
    else:
        return f"{size / (1024 * 1024 * 1024):.2f}GB"


def format_duration(seconds):
    if seconds <= 0:
        return ""
    mins = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{mins:02d}:{secs:02d}"


def parse_mpeg_frame_header(data, offset):
    if offset + 4 > len(data):
        return None
    b = data[offset:offset+4]
    if b[0] != 0xFF or (b[1] & 0xE0) != 0xE0:
        return None
    bitrate_idx = (b[2] >> 4) & 0x0F
    sample_idx = (b[2] >> 2) & 0x03
    padding = (b[2] >> 1) & 0x01
    channel_mode = (b[3] >> 6) & 0x03
    bitrate_table = {
        1: 32, 2: 40, 3: 48, 4: 56, 5: 64, 6: 80, 7: 96,
        8: 112, 9: 128, 10: 160, 11: 192, 12: 224, 13: 256, 14: 320
    }
    bitrate = bitrate_table.get(bitrate_idx, 0)
    if bitrate == 0:
        return None
    sample_rates = {0: 44100, 1: 48000, 2: 32000}
    sample_rate = sample_rates.get(sample_idx, 0)
    channels = "Mono" if channel_mode == 3 else "Stereo"
    if sample_rate > 0:
        frame_size = int(144 * bitrate * 1000 / sample_rate + padding)
    else:
        frame_size = 0
    return {
        'bitrate': bitrate,
        'sample_rate': sample_rate,
        'channels': channels,
        'frame_size': frame_size
    }


def brute_force_mp3_scan(filepath):
    try:
        with open(filepath, 'rb') as f:
            data = f.read()
    except:
        return None
    if len(data) < 100:
        return None
    offset = 0
    if data[:3] == b'ID3':
        try:
            id3_size = struct.unpack('>I', b'\x00' + data[6:9])[0]
            offset = 10 + id3_size
        except:
            offset = 0
    max_scan = min(offset + 65536, len(data) - 4)
    first_frame = None
    for i in range(offset, max_scan):
        frame = parse_mpeg_frame_header(data, i)
        if frame and frame['bitrate'] > 0:
            first_frame = frame
            break
    if not first_frame:
        return None
    file_size = len(data)
    bitrate = first_frame['bitrate']
    duration = (file_size * 8) / (bitrate * 1000) if bitrate > 0 else 0
    return {
        'duration': duration,
        'duration_str': format_duration(duration),
        'bitrate': bitrate,
        'quality': f"{bitrate}k",
        'sample_rate': first_frame['sample_rate']
    }


def get_file_detailed_info(filepath):
    info = {'size': 0, 'size_str': '', 'quality': '', 'duration_str': '', 'bitrate': 0}
    try:
        info['size'] = os.path.getsize(filepath)
        info['size_str'] = format_file_size(info['size'])
        ext = os.path.splitext(filepath)[1].lower()
        if ext == '.mp3':
            result = brute_force_mp3_scan(filepath)
            if result:
                info['duration'] = result['duration']
                info['duration_str'] = result['duration_str']
                info['bitrate'] = result['bitrate']
                if info['bitrate'] >= 320:
                    info['quality'] = f"{info['bitrate']}k(高)"
                elif info['bitrate'] >= 192:
                    info['quality'] = f"{info['bitrate']}k(中)"
                elif info['bitrate'] >= 128:
                    info['quality'] = f"{info['bitrate']}k(低)"
                else:
                    info['quality'] = f"{info['bitrate']}k"
                return info
        if MUTAGEN_OK:
            audio = None
            if ext == '.mp3':
                audio = MP3(filepath)
            elif ext == '.m4a':
                audio = MP4(filepath)
            elif ext == '.flac':
                audio = FLAC(filepath)
            if audio:
                if hasattr(audio.info, 'length'):
                    info['duration'] = audio.info.length
                    info['duration_str'] = format_duration(info['duration'])
                if hasattr(audio.info, 'bitrate'):
                    info['bitrate'] = audio.info.bitrate // 1000
                    if info['bitrate'] >= 320:
                        info['quality'] = f"{info['bitrate']}k(高)"
                    elif info['bitrate'] >= 192:
                        info['quality'] = f"{info['bitrate']}k(中)"
                    else:
                        info['quality'] = f"{info['bitrate']}k"
        if not info['quality']:
            fname = os.path.basename(filepath)
            if '320' in fname:
                info['quality'] = "320k(高)"
            elif '192' in fname:
                info['quality'] = "192k(中)"
            elif '128' in fname:
                info['quality'] = "128k(低)"
            elif 'flac' in fname.lower():
                info['quality'] = "FLAC"
        if not info['duration_str']:
            fname = os.path.basename(filepath)
            time_match = re.search(r'(\d{1,2}[:：]\d{2})', fname)
            if time_match:
                info['duration_str'] = time_match.group(1)
    except Exception as e:
        pass
    return info


def normalize_name(name):
    name = re.sub(r'\s+', '', name)
    name = re.sub(r'[^\w\u4e00-\u9fa5]', '', name)
    return name.lower()


class SearchThread(QThread):
    search_finished = pyqtSignal(list)
    search_error = pyqtSignal(str)

    def __init__(self, keyword, session, search_type='music'):
        super().__init__()
        self.keyword = keyword
        self.session = session
        self.search_type = search_type
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.8',
            'Connection': 'keep-alive',
            'Referer': BASE_URL,
        }

    def run(self):
        try:
            play_list = []
            for page in range(1, 5):
                time.sleep(random.uniform(1.0, 2.0))
                if self.search_type == 'mv':
                    query_url = f'http://www.22a5.com/mp4/search/{self.keyword}/{page}.html'
                else:
                    query_url = f'http://www.22a5.com/so/{self.keyword}/{page}.html'
                for attempt in range(3):
                    try:
                        response = self.session.get(query_url, headers=self.headers, timeout=15, verify=False)
                        if response.status_code != 200:
                            break
                        soup = BeautifulSoup(response.text, 'html.parser')
                        container = soup.find('div', class_='play_list')
                        if container:
                            play_list.extend(container.find_all('li'))
                            break
                    except:
                        time.sleep(2 ** attempt)
                        continue
            self.search_finished.emit(play_list)
        except Exception as e:
            self.search_error.emit(str(e))


class MusicDownloaderThread(QThread):
    progress_signal = pyqtSignal(int, int, int)
    finished_signal = pyqtSignal(int, str, bool)
    error_signal = pyqtSignal(str)
    finished_all = pyqtSignal()

    def __init__(self, music_list, download_path, quality_mode='highest', download_type='music'):
        super().__init__()
        self.music_list = music_list
        self.download_path = download_path
        self.quality_mode = quality_mode
        self.download_type = download_type
        self.session = Session()
        self.running = True
        self.headers = {
            'Referer': BASE_URL,
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'
        }
        
        self.quality_configs = {
            'flac': {'name': '无损音质', 'params': [{'id': None, 'type': 'music', 'quality': 'flac'}], 'ext': '.flac'},
            '320': {'name': '超清音质(320k)', 'params': [{'id': None, 'type': 'music', 'quality': '320'}], 'ext': '.mp3'},
            '192': {'name': '高清音质(192k)', 'params': [{'id': None, 'type': 'music', 'quality': '192'}], 'ext': '.mp3'},
            '128': {'name': '标准音质(128k)', 'params': [{'id': None, 'type': 'music', 'quality': '128'}], 'ext': '.mp3'},
            'highest': {'name': '自动选择', 'params': []}
        }
        self.quality_priority = ['320', '192', '128', 'flac']

    def get_mv_url(self, mv_url):
        try:
            headers = {'User-Agent': 'Mozilla/5.0', 'Referer': BASE_URL}
            response = self.session.get(mv_url, headers=headers, timeout=15, verify=False)
            soup = BeautifulSoup(response.text, 'html.parser')
            for link in soup.find_all('a', href=True):
                text = link.get_text(strip=True)
                href = link.get('href', '')
                if ('电信线路' in text or '移动线路' in text) and href.startswith('http'):
                    return href
            for link in soup.find_all('a', href=True):
                href = link.get('href', '')
                if href.endswith('.mp4') and href.startswith('http'):
                    return href
            video = soup.find('video')
            if video and video.get('src'):
                return video.get('src')
            return None
        except:
            return None

    def get_music_url(self, music_id, music_name):
        if self.quality_mode == 'highest':
            for quality_key in self.quality_priority:
                for params_template in self.quality_configs[quality_key]['params']:
                    try:
                        params = params_template.copy()
                        params['id'] = music_id
                        response = self.session.post(API_URL, headers=self.headers, data=params, timeout=30, verify=False)
                        if response.status_code == 200:
                            data = response.json()
                            if data.get('msg') == 1 and data.get('url'):
                                return data['url'], self.quality_configs[quality_key]['name'], self.quality_configs[quality_key]['ext']
                    except:
                        continue
            return None, None, None
        else:
            config = self.quality_configs.get(self.quality_mode, self.quality_configs['128'])
            for params_template in config['params']:
                try:
                    params = params_template.copy()
                    params['id'] = music_id
                    response = self.session.post(API_URL, headers=self.headers, data=params, timeout=30, verify=False)
                    if response.status_code == 200:
                        data = response.json()
                        if data.get('msg') == 1 and data.get('url'):
                            return data['url'], config['name'], config['ext']
                except:
                    continue
            return None, None, None

    def download_file(self, url, filepath, progress_callback):
        headers = {'User-Agent': self.headers['User-Agent']}
        response = self.session.get(url, headers=headers, stream=True, timeout=120, verify=False)
        response.raise_for_status()
        total = int(response.headers.get('content-length', 0))
        down = 0
        with open(filepath, 'wb') as f:
            for chunk in response.iter_content(1024):
                if not self.running:
                    return False
                if chunk:
                    f.write(chunk)
                    down += len(chunk)
                    if total:
                        progress_callback(int(down/total*100))
        return True

    def run(self):
        total = len(self.music_list)
        for idx, (name, url) in enumerate(self.music_list):
            if not self.running:
                break
            self.progress_signal.emit(idx+1, total, 0)
            try:
                if url.startswith('http') and (url.endswith('.mp4') or '.mp4?' in url):
                    ext = '.mp4'
                    clean = clean_filename(name) or f"mv_{idx+1}"
                    safe = re.sub(r'[\\/*?:"<>|]', '', clean)
                    filename = f"{safe}{ext}"
                    filepath = os.path.join(self.download_path, filename)
                    def update(p): self.progress_signal.emit(idx+1, total, p)
                    if self.download_file(url, filepath, update) and self.running:
                        self.finished_signal.emit(idx, filename, True)
                    else:
                        self.finished_signal.emit(idx, name, False)
                elif self.download_type == 'mv':
                    dl_url = self.get_mv_url(url)
                    if not dl_url:
                        self.error_signal.emit(f"跳过: {name}")
                        self.finished_signal.emit(idx, name, False)
                        continue
                    clean = clean_filename(name) or f"mv_{idx+1}"
                    safe = re.sub(r'[\\/*?:"<>|]', '', clean)
                    filename = f"{safe}.mp4"
                    filepath = os.path.join(self.download_path, filename)
                    def update(p): self.progress_signal.emit(idx+1, total, p)
                    if self.download_file(dl_url, filepath, update) and self.running:
                        self.finished_signal.emit(idx, filename, True)
                    else:
                        self.finished_signal.emit(idx, name, False)
                else:
                    parts = urlparse(url).path.split('/')
                    if not parts or not parts[-1].endswith('.html'):
                        self.error_signal.emit(f"跳过: {name}")
                        self.finished_signal.emit(idx, name, False)
                        continue
                    mid = parts[-1].replace('.html', '')
                    if not mid:
                        self.error_signal.emit(f"跳过: {name}")
                        self.finished_signal.emit(idx, name, False)
                        continue
                    mu, qn, ext = self.get_music_url(mid, name)
                    if not mu:
                        self.error_signal.emit(f"跳过: {name}")
                        self.finished_signal.emit(idx, name, False)
                        continue
                    clean = clean_filename(name)
                    safe = re.sub(r'[\\/*?:"<>|]', '', clean)
                    filename = f"{safe}{ext}"
                    filepath = os.path.join(self.download_path, filename)
                    def update(p): self.progress_signal.emit(idx+1, total, p)
                    if self.download_file(mu, filepath, update) and self.running:
                        self.finished_signal.emit(idx, filename, True)
                    else:
                        self.finished_signal.emit(idx, name, False)
            except Exception as e:
                if self.running:
                    self.finished_signal.emit(idx, name, False)
                    self.error_signal.emit(f"失败: {name}")
        self.finished_all.emit()

    def stop(self):
        self.running = False


class ClickableVideoWidget(QVideoWidget):
    doubleClicked = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background-color: #000; border-radius: 8px;")
        
    def mouseDoubleClickEvent(self, event):
        self.doubleClicked.emit()
        super().mouseDoubleClickEvent(event)


class MusicDownloaderApp(QMainWindow):
    def __init__(self):
        super().__init__()
        
        self.default_path = "D:\\music"
        self.current_theme = "薄荷绿意"
        self.download_thread = None
        self.current_search_type = 'music'
        self.is_fullscreen = False
        self.normal_geometry = None
        
        self.download_path = self.load_saved_path()
        self.quality_mode = self.load_quality_mode()
        os.makedirs(self.download_path, exist_ok=True)
        
        # 初始化播放器
        self.player = QMediaPlayer()
        self.video_widget = ClickableVideoWidget()
        self.audio_output = QAudioOutput()
        self.player.setVideoOutput(self.video_widget)
        self.player.setAudioOutput(self.audio_output)
        self.audio_output.setVolume(0.7)
        
        # 连接双击全屏信号
        self.video_widget.doubleClicked.connect(self.toggle_fullscreen)
        
        self.current_playlist = []
        self.current_index = -1
        # 添加以下两行
        self.video_play_mode = None  # 记录视频播放模式: 'audio' 或 'video'
        self.remember_video_mode = False  # 是否记住选择

        self.init_ui()
        self.setup_connections()
        self.session = Session()
        self.session_ask()

        # 播放器信号
        self.player.positionChanged.connect(self.update_position)
        self.player.durationChanged.connect(self.update_duration)
        self.player.playbackStateChanged.connect(self.on_playback_state_changed)
        self.player.mediaStatusChanged.connect(self.on_media_status_changed)
        
        self.scan_download_folder()

    def load_saved_path(self):
        try:
            if os.path.exists("download_path.txt"):
                with open("download_path.txt", "r") as f:
                    path = f.read().strip()
                    if path and os.path.isdir(path):
                        return path
        except:
            pass
        return self.default_path

    def load_quality_mode(self):
        try:
            if os.path.exists("quality_mode.txt"):
                with open("quality_mode.txt", "r") as f:
                    mode = f.read().strip()
                    if mode in ['highest', 'flac', '320', '192', '128']:
                        return mode
        except:
            pass
        return 'highest'

    def save_quality_mode(self, mode):
        try:
            with open("quality_mode.txt", "w") as f:
                f.write(mode)
        except:
            pass

    def save_path_to_file(self, path):
        try:
            with open("download_path.txt", "w") as f:
                f.write(path)
        except:
            pass

    def change_theme(self):
        themes = list(THEMES.keys())
        idx = themes.index(self.current_theme) if self.current_theme in themes else 0
        self.current_theme = themes[(idx+1)%len(themes)]
        apply_theme(QApplication.instance(), self.current_theme)
        self.update_path_style()

    def set_theme(self, name):
        self.current_theme = name
        apply_theme(QApplication.instance(), name)
        self.update_path_style()

    def update_path_style(self):
        theme = THEMES[self.current_theme]
        self.path_label.setStyleSheet(f"background-color: {theme['accent']}; color: white; padding: 4px 12px; border-radius: 16px;")

    def enable_buttons(self, en):
        for btn in [self.search_btn, self.download_btn, self.select_all_btn,
                    self.clear_selection_btn, self.path_btn, self.quality_combo,
                    self.batch_download_check, self.theme_btn, self.type_combo,
                    self.direct_download_btn, self.mv_url_input]:
            btn.setEnabled(en)

    def reset_ui_state(self):
        self.progress_bar.setVisible(False)
        self.progress_bar.setValue(0)
        self.enable_buttons(True)
        self.stop_download_btn.setEnabled(False)  # 添加这一行：禁用停止按钮
        self.status_bar.showMessage("所有下载任务已完成!", 3000)

    def update_search_items_with_downloaded_files(self):
        if not os.path.exists(self.download_path):
            return
        
        exts = ('.mp3', '.m4a', '.flac', '.wav', '.ogg', '.mp4')
        downloaded_files = {}
        
        for f in os.listdir(self.download_path):
            if f.lower().endswith(exts):
                filepath = os.path.join(self.download_path, f)
                
                artist = ""
                song_name = ""
                
                match = re.search(r'^([^《]+)《([^》]+)》', f)
                if match:
                    artist = match.group(1).strip()
                    song_name = match.group(2).strip()
                else:
                    match = re.search(r'^([^-]+)-([^.-]+)', f)
                    if match:
                        artist = match.group(1).strip()
                        song_name = match.group(2).strip()
                    else:
                        song_name = f.rsplit('.', 1)[0]
                
                norm_artist = normalize_name(artist) if artist else ""
                norm_song = normalize_name(song_name)
                
                info = get_file_detailed_info(filepath)
                
                downloaded_files[norm_song] = info
                if norm_artist:
                    downloaded_files[f"{norm_artist}_{norm_song}"] = info
                downloaded_files[f] = info
        
        for i in range(self.result_list.count()):
            item = self.result_list.item(i)
            if not item:
                continue
            item_text = item.text()
            clean_text = re.sub(r'^[\d\s]+[🎵🎬]\s+', '', item_text)
            clean_text = re.sub(r'\s*\[.*?\]', '', clean_text)
            clean_text = clean_text.strip()
            
            search_artist = ""
            search_song = clean_text
            if '-' in clean_text:
                parts = clean_text.split('-', 1)
                search_artist = parts[0].strip()
                search_song = parts[1].strip()
            
            norm_search_artist = normalize_name(search_artist) if search_artist else ""
            norm_search_song = normalize_name(search_song)
            
            matched = False
            matched_info = None
            for key, info in downloaded_files.items():
                if norm_search_song and norm_search_song == key:
                    matched_info = info
                    matched = True
                    break
                elif norm_search_artist and f"{norm_search_artist}_{norm_search_song}" == key:
                    matched_info = info
                    matched = True
                    break
                elif clean_text in key or key in clean_text:
                    matched_info = info
                    matched = True
                    break
            
            if matched and matched_info:
                old_text = re.sub(r'\s*\[.*?\]', '', item_text)
                info_parts = []
                if matched_info.get('quality'):
                    info_parts.append(f"🎧{matched_info['quality']}")
                if matched_info.get('duration_str'):
                    info_parts.append(f"⏱{matched_info['duration_str']}")
                if matched_info.get('size_str'):
                    info_parts.append(f"💾{matched_info['size_str']}")
                
                if info_parts:
                    new_text = old_text + " [" + " ".join(info_parts) + "]"
                    item.setText(new_text)
            else:
                old_text = re.sub(r'\s*\[.*?\]', '', item_text)
                if old_text != item_text:
                    item.setText(old_text)

    def scan_download_folder(self):
        if not os.path.exists(self.download_path):
            return
        
        self.status_bar.showMessage("正在扫描播放列表...", 1000)
        exts = ('.mp3', '.m4a', '.flac', '.wav', '.ogg', '.mp4')
        files_info = []
        
        for f in os.listdir(self.download_path):
            if f.lower().endswith(exts):
                filepath = os.path.join(self.download_path, f)
                info = get_file_detailed_info(filepath)
                
                display_parts = [f]
                if info.get('quality'):
                    display_parts.append(f"[🎧{info['quality']}]")
                if info.get('duration_str'):
                    display_parts.append(f"[⏱{info['duration_str']}]")
                if info.get('size_str'):
                    display_parts.append(f"[💾{info['size_str']}]")
                
                display_name = ' '.join(display_parts)
                
                files_info.append({
                    'name': f,
                    'path': filepath,
                    'display': display_name,
                    'mtime': os.path.getmtime(filepath)
                })
        
        files_info.sort(key=lambda x: x['mtime'], reverse=True)
        
        current_file = None
        if self.current_index >= 0 and self.current_index < len(self.current_playlist):
            current_file = os.path.basename(self.current_playlist[self.current_index])
        
        self.playlist_widget.blockSignals(True)
        self.playlist_widget.clear()
        self.current_playlist = []
        new_index = -1
        for i, info in enumerate(files_info):
            self.playlist_widget.addItem(info['display'])
            self.current_playlist.append(info['path'])
            if current_file and info['name'] == current_file:
                new_index = i
        self.current_index = new_index
        if self.current_index >= 0:
            self.playlist_widget.setCurrentRow(self.current_index)
        self.playlist_widget.blockSignals(False)
        
        self.status_bar.showMessage(f"播放列表已刷新，共 {len(files_info)} 个文件", 2000)

    def init_ui(self):
        screen = QApplication.primaryScreen().geometry()
        width = int(screen.width() * 0.75)
        height = int(screen.height() * 0.8)
        x = (screen.width() - width) // 2
        y = (screen.height() - height) // 2
        
        self.setWindowTitle("音视频下载器")

        # AUTO_INJECTED_ICON - 窗口图标设置
        if getattr(sys, 'frozen', False):
            _base = sys._MEIPASS
        else:
            _base = os.path.dirname(__file__)
            _icon_path = os.path.join(_base, "music.ico")
        if os.path.exists(_icon_path):
            try:
                self.setWindowIcon(QIcon(_icon_path))
            except:
                pass
        # END AUTO_INJECTED_ICON
   
        self.setGeometry(x, y, width, height)
        self.setMinimumSize(900, 600)

        menubar = self.menuBar()
        theme_menu = menubar.addMenu("")
        for name in THEMES:
            act = QAction(name, self)
            act.triggered.connect(lambda checked, t=name: self.set_theme(t))
            theme_menu.addAction(act)
        theme_menu.addSeparator()
        about = QAction("关于", self)
        about.triggered.connect(lambda: QMessageBox.about(self, "关于", "音乐下载器 v3.0"))
        theme_menu.addAction(about)

        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        #main_layout = QHBoxLayout(main_widget)
        main_layout = QHBoxLayout(main_widget)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(10)

        # 水平容器存放左右面板
        horizontal_layout = QHBoxLayout()

        # ==================== 左侧面板 ====================
        left_panel = QWidget()
        left_panel.setMinimumWidth(320)
        left_panel.setMaximumWidth(400)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)

        # 标题
        title_label = QLabel("下载器")
        title_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        left_layout.addWidget(title_label)

        # 路径显示
        theme = THEMES[self.current_theme]
        self.path_label = QLabel(f"📁 {self.download_path}")
        self.path_label.setStyleSheet(f"background-color: {theme['accent']}; color: white; padding: 4px 12px; border-radius: 16px;")
        left_layout.addWidget(self.path_label)

        # 第1行：类型 + 搜索框 + 搜索按钮
        row1 = QHBoxLayout()
        self.type_combo = QComboBox()
        self.type_combo.addItem("音乐", "music")
        self.type_combo.addItem("MV", "mv")
        self.type_combo.setFixedWidth(60)
        row1.addWidget(self.type_combo)
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("输入歌曲、歌手...")
        row1.addWidget(self.search_input)
        
        self.search_btn = QPushButton("搜索")
        self.search_btn.setProperty("level", "primary")
        self.search_btn.setFixedWidth(60)
        row1.addWidget(self.search_btn)
        left_layout.addLayout(row1)

        # 第2行：直接下载链接
        row2 = QHBoxLayout()
        self.mv_url_input = QLineEdit()
        self.mv_url_input.setPlaceholderText("粘贴MP4链接...")
        row2.addWidget(self.mv_url_input)
        self.direct_download_btn = QPushButton("下载")
        self.direct_download_btn.setProperty("level", "primary")
        self.direct_download_btn.setFixedWidth(60)
        row2.addWidget(self.direct_download_btn)
        left_layout.addLayout(row2)

        # 搜索结果
        result_label = QLabel("搜索结果")
        result_label.setStyleSheet("font-weight: bold; margin-top: 5px;")
        left_layout.addWidget(result_label)
        
        self.result_list = QListWidget()
        self.result_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.result_list.setMinimumHeight(200)
        left_layout.addWidget(self.result_list)

        # 控制栏
        control_bar = QHBoxLayout()
        control_bar.setSpacing(5)  # 减小按钮间距
        self.select_all_btn = QPushButton("全选")
        self.select_all_btn.setProperty("level", "success")
        self.select_all_btn.setFixedWidth(40)
        #self.select_all_btn.setMinimumWidth(40)  # 添加这行
        self.clear_selection_btn = QPushButton("取消")
        self.clear_selection_btn.setProperty("level", "danger")
        self.clear_selection_btn.setFixedWidth(40)
        #self.select_all_btn.setMinimumWidth(40)  # 添加这行
        self.download_btn = QPushButton("下载")
        self.download_btn.setProperty("level", "primary")
        self.download_btn.setFixedWidth(40)
        #self.select_all_btn.setMinimumWidth(40)  # 添加这行
        control_bar.addWidget(self.select_all_btn)
        control_bar.addWidget(self.clear_selection_btn)
        control_bar.addWidget(self.download_btn)
        control_bar.addStretch()
        
        control_bar.addWidget(QLabel("音质:"))
        self.quality_combo = QComboBox()
        self.quality_combo.addItem("自动", "highest")
        self.quality_combo.addItem("320k", "320")
        self.quality_combo.addItem("192k", "192")
        self.quality_combo.addItem("128k", "128")
        self.quality_combo.addItem("FLAC", "flac")
        idx = self.quality_combo.findData(self.quality_mode)
        if idx >= 0:
            self.quality_combo.setCurrentIndex(idx)
        self.quality_combo.setFixedWidth(40)
        self.quality_combo.setStyleSheet("min-width: 45px;")  # 覆盖样式表
        #self.select_all_btn.setMinimumWidth(40)  # 添加这行
        control_bar.addWidget(self.quality_combo)
        
        self.batch_download_check = QCheckBox("批量")
        control_bar.addWidget(self.batch_download_check)
        left_layout.addLayout(control_bar)

        # 底部按钮
        bottom_btns = QHBoxLayout()
        control_bar.setSpacing(5)  # 减小按钮间距
        self.path_btn = QPushButton("下载路径")
        self.path_btn.setFixedWidth(46)
        self.path_btn.setStyleSheet("min-width: 46px;")  # 覆盖样式表
        self.theme_btn = QPushButton("切换主题")
        self.theme_btn.setFixedWidth(46)
        self.theme_btn.setStyleSheet("min-width: 46px;")  # 覆盖样式表
        bottom_btns.addWidget(self.path_btn)
        bottom_btns.addWidget(self.theme_btn)
        # 停止下载按钮
        self.stop_download_btn = QPushButton("停止下载")
        self.stop_download_btn.setProperty("level", "danger")
        self.stop_download_btn.setFixedWidth(46)
        self.stop_download_btn.setStyleSheet("min-width: 46px;")  # 覆盖样式表
        self.stop_download_btn.setEnabled(False)
        bottom_btns.addWidget(self.stop_download_btn)
        # 进度条放在同一行，占满剩余空间
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setMinimumHeight(20)
        bottom_btns.addWidget(self.progress_bar, 1)  # 拉伸因子1，占满剩余空间


        bottom_btns.addStretch()
        left_layout.addLayout(bottom_btns)

        # ==================== 右侧面板 ====================
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        # 播放器标题
        player_title = QLabel("🎵🎬播放器")
        player_title.setStyleSheet("font-weight: bold;")
        right_layout.addWidget(player_title)

        # 视频窗口（默认隐藏）
        self.video_widget.setVisible(False)
        self.video_widget.setMinimumHeight(250)
        self.video_widget.setMinimumWidth(330)
        # 让视频窗口自动适应视频本身的比例
        #self.video_widget.setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
        right_layout.addWidget(self.video_widget)
              # 播放列表
        playlist_header = QHBoxLayout()
        playlist_header.addWidget(QLabel("播放列表:"))
        refresh_btn = QPushButton("刷新")
        refresh_btn.setFixedWidth(55)
        refresh_btn.clicked.connect(self.scan_download_folder)
        playlist_header.addStretch()
        playlist_header.addWidget(refresh_btn)
        right_layout.addLayout(playlist_header)
        
        self.playlist_widget = QListWidget()
        self.playlist_widget.setMinimumHeight(120)
        self.playlist_widget.itemDoubleClicked.connect(self.play_selected)
        right_layout.addWidget(self.playlist_widget)

        # 播放控制
        ctrl_row = QHBoxLayout()
        self.play_btn = QPushButton("▶播放")
        self.pause_btn = QPushButton("⏸暂停")
        self.stop_btn = QPushButton("⏹停止")
        self.prev_btn = QPushButton("⏮上一首")
        self.next_btn = QPushButton("⏭下一首")
        for btn in (self.play_btn, self.pause_btn, self.stop_btn, self.prev_btn, self.next_btn):
            btn.setFixedWidth(55)
            ctrl_row.addWidget(btn)
        ctrl_row.addStretch()
        
        ctrl_row.addWidget(QLabel("音量"))
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(70)
        self.volume_slider.setFixedWidth(80)
        ctrl_row.addWidget(self.volume_slider)
        # 添加"记住视频播放模式"复选框
        self.remember_mode_checkbox = QCheckBox("记住模式")
        self.remember_mode_checkbox.setStyleSheet("font-size: 11px;")
        ctrl_row.addWidget(self.remember_mode_checkbox)
        right_layout.addLayout(ctrl_row)

        # 进度条
        prog_row = QHBoxLayout()
        self.current_time_label = QLabel("00:00")
        self.position_slider = QSlider(Qt.Orientation.Horizontal)
        self.position_slider.setRange(0, 1000)
        self.position_slider.sliderMoved.connect(self.set_position)
        self.duration_label = QLabel("00:00")
        prog_row.addWidget(self.current_time_label)
        prog_row.addWidget(self.position_slider)
        prog_row.addWidget(self.duration_label)
        right_layout.addLayout(prog_row)

        # 添加到主布局
        main_layout.addWidget(left_panel)
        main_layout.addWidget(right_panel, 1)
        # 将水平容器添加到主布局
        #main_layout.addLayout(horizontal_layout)
        # 替换原来的 main_layout.addWidget 部分
        #splitter = QSplitter(Qt.Orientation.Horizontal)
        #splitter.addWidget(left_panel)
        #splitter.addWidget(right_panel)
        #splitter.setSizes([350, 700])  # 初始宽度
        #main_layout.addWidget(splitter)
     

        # 状态栏
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
       
        self.result_count_label = QLabel("就绪")
        self.status_bar.addWidget(self.result_count_label)
        copyright_label = QLabel("仅供学习娱乐")
        self.status_bar.addPermanentWidget(copyright_label)

        apply_theme(QApplication.instance(), self.current_theme)

        # 信号连接
        self.volume_slider.valueChanged.connect(lambda v: self.audio_output.setVolume(v / 100))
        self.play_btn.clicked.connect(self.play_current)
        self.pause_btn.clicked.connect(lambda: self.player.pause())
        self.stop_btn.clicked.connect(lambda: self.player.stop())
        self.prev_btn.clicked.connect(self.play_previous)
        self.next_btn.clicked.connect(self.play_next)

    def setup_connections(self):
        self.search_btn.clicked.connect(self.start_search_thread)
        self.download_btn.clicked.connect(self.download_selected)
        self.stop_download_btn.clicked.connect(self.stop_download)  # 添加这一行
        self.select_all_btn.clicked.connect(lambda: self.result_list.selectAll())
        self.clear_selection_btn.clicked.connect(lambda: self.result_list.clearSelection())
        self.quality_combo.currentIndexChanged.connect(lambda: self.save_quality_mode(self.quality_combo.currentData()))
        self.direct_download_btn.clicked.connect(self.download_direct)
        self.path_btn.clicked.connect(self.select_download_path)
        self.theme_btn.clicked.connect(self.change_theme)

    def session_ask(self):
        try:
            self.session.get(BASE_URL, headers={'User-Agent': 'Mozilla/5.0'}, timeout=10, verify=False)
        except:
            pass

    # ========== 全屏功能 ==========
    def toggle_fullscreen(self):
        if self.is_fullscreen:
            self.video_widget.setParent(self.centralWidget().layout().itemAt(1).widget())
            self.player.setVideoOutput(self.video_widget)
            self.video_widget.show()
            self.showNormal()
            self.is_fullscreen = False
        else:
            self.normal_geometry = self.geometry()
            self.video_widget.setParent(None)
            self.player.setVideoOutput(self.video_widget)
            self.video_widget.showFullScreen()
            self.is_fullscreen = True

               # ========== 播放器方法 ==========
    def play_selected(self, item):
        index = self.playlist_widget.row(item)
        self.current_index = index
        self.play_current()

    def play_current(self):
        if self.current_index < 0 or self.current_index >= len(self.current_playlist):
            self.status_bar.showMessage("没有可播放的项目", 1000)
            return
        try:
            filepath = self.current_playlist[self.current_index]
            ext = os.path.splitext(filepath)[1].lower()
            video_exts = ('.mp4', '.avi', '.mkv', '.mov', '.flv', '.wmv', '.m4v')
            
            # 判断是否为视频
            is_video = ext in video_exts
            
            if is_video:
                 # 如果已经记住选择且复选框勾选，直接使用
                if self.remember_video_mode and self.video_play_mode:
                    use_video = (self.video_play_mode == 'video')
                else:
                    # 视频文件：询问用户选择模式
                    msg_box = QMessageBox(self)
                    msg_box.setWindowTitle("播放模式")
                    msg_box.setText(f"{os.path.basename(filepath)}\n\n请选择:")
                    audio_btn = msg_box.addButton("仅音频", QMessageBox.ButtonRole.YesRole)
                    video_btn = msg_box.addButton("视频", QMessageBox.ButtonRole.NoRole)
                    cancel_btn = msg_box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
                    msg_box.exec()
                
                    clicked = msg_box.clickedButton()
                    if clicked == cancel_btn:
                       return

                    use_video = (clicked == video_btn)
                    self.video_play_mode = 'video' if use_video else 'audio'
                
                    # 如果界面的复选框被勾选，则记住选择
                    if self.remember_mode_checkbox.isChecked():
                        self.remember_video_mode = True
                        self.status_bar.showMessage("已记住视频播放模式，下次不再询问", 2000)

                if use_video:
                    self.video_widget.setVisible(True)
                    self.status_bar.showMessage(f"播放视频: {os.path.basename(filepath)}", 2000)
                else:
                    self.video_widget.setVisible(False)
                    self.status_bar.showMessage(f"播放音频: {os.path.basename(filepath)}", 2000)
            else:
                # 音频文件：隐藏视频窗口
                self.video_widget.setVisible(False)
                self.status_bar.showMessage(f"播放: {os.path.basename(filepath)}", 2000)
            
            self.player.stop()
            QApplication.processEvents()
            
            url = QUrl.fromLocalFile(filepath)
            self.player.setSource(url)
            self.player.play()
            
            self.playlist_widget.setCurrentRow(self.current_index)
            
        except Exception as e:
            self.status_bar.showMessage(f"播放失败: {str(e)}", 2000)

    def play_previous(self):
        if self.current_index > 0:
            self.current_index -= 1
            self.play_current()
        else:
            self.status_bar.showMessage("已是第一首", 1000)

    def play_next(self):
        if self.current_index < len(self.current_playlist) - 1:
            self.current_index += 1
            self.play_current()
        else:
            self.status_bar.showMessage("已是最后一首", 1000)

    def update_position(self, pos):
        self.position_slider.blockSignals(True)
        if self.player.duration() > 0:
            self.position_slider.setValue(int(pos / self.player.duration() * 1000))
        self.position_slider.blockSignals(False)
        self.current_time_label.setText(self.format_time(pos))

    def update_duration(self, dur):
        self.duration_label.setText(self.format_time(dur))

    def format_time(self, ms):
        s = ms // 1000
        m = s // 60
        s = s % 60
        return f"{m:02d}:{s:02d}"

    def set_position(self, value):
        if self.player.duration() > 0:
            self.player.setPosition(int(value / 1000 * self.player.duration()))

    def on_playback_state_changed(self, state):
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.play_btn.setText("播放中...")
        else:
            self.play_btn.setText("▶播放")

    def on_media_status_changed(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.play_next()

    # ========== 搜索下载方法 ==========
    def start_search_thread(self):
        kw = self.search_input.text().strip()
        if not kw:
            self.show_warning("请输入搜索关键词")
            return
        self.current_search_type = self.type_combo.currentData()
        self.result_list.clear()
        self.search_btn.setEnabled(False)
        self.search_btn.setText("搜索")
        self.result_count_label.setText("搜索")
        self.search_thread = SearchThread(kw, self.session, self.current_search_type)
        self.search_thread.search_finished.connect(self.handle_search_results)
        self.search_thread.search_error.connect(lambda: None)
        self.search_thread.start()

    def handle_search_results(self, play_list):
        self.search_btn.setEnabled(True)
        self.search_btn.setText("搜索..")
        if play_list:
            for idx, li in enumerate(play_list, 1):
                try:
                    link = li.find('a')
                    if link:
                        name = clean_filename(link.text.strip()) or link.text.strip()
                        href = link.get('href', '')
                        if not href.startswith('http'):
                            if self.current_search_type == 'mv':
                                href = BASE_URL + href if href.startswith('/') else f"{BASE_URL}/mp4/{href}"
                            else:
                                href = BASE_URL + href
                        prefix = "🎬" if self.current_search_type == 'mv' else "🎵"
                        item = QListWidgetItem(f"{idx}. {prefix} {name}")
                        item.setData(Qt.ItemDataRole.UserRole, (name, href))
                        self.result_list.addItem(item)
                except:
                    pass
            self.result_count_label.setText(f"找到 {len(play_list)} 个")
            self.update_search_items_with_downloaded_files()
        else:
            self.result_count_label.setText("未找到")

    def download_direct(self):
        inp = self.mv_url_input.text().strip()
        if not inp:
            self.show_warning("请输入链接")
            return
        if not inp.startswith('http'):
            inp = 'http://' + inp
        if '.mp4' in inp:
            name = re.search(r'/([^/]+\.mp4)', inp)
            mv_name = name.group(1).replace('.mp4', '') if name else "video"
            self.perform_download([(mv_name, inp)], 'direct')
        else:
            if '22a5.com' not in inp or '/mp4/' not in inp:
                self.show_warning("请输入正确的MV详情页网址或MP4链接")
                return
            name = re.search(r'/mp4/([^./]+)\.html', inp)
            mv_name = name.group(1) if name else "mv"
            self.perform_download([(mv_name, inp)], 'mv')

    def download_selected(self):
        sel = self.result_list.selectedItems()
        if not sel:
            self.show_warning("请先选择")
            return
        lst = [(item.data(Qt.ItemDataRole.UserRole)[0], item.data(Qt.ItemDataRole.UserRole)[1]) for item in sel]
        if self.current_search_type == 'mv':
            self.perform_download(lst, 'mv')
        else:
            self.perform_download(lst, 'music')

    def perform_download(self, dlist, dtype):
        if not dlist:
            return
        self.enable_buttons(False)
        self.stop_download_btn.setEnabled(True)  # 添加这一行：启用停止按钮
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.download_thread = MusicDownloaderThread(dlist, self.download_path, self.quality_combo.currentData(), dtype)
        self.download_thread.progress_signal.connect(self.update_download_progress)
        self.download_thread.finished_signal.connect(self.download_finished)
        self.download_thread.error_signal.connect(lambda msg: self.status_bar.showMessage(msg, 2000))
        self.download_thread.finished_all.connect(self.reset_ui_state)
        self.download_thread.start()
        self.status_bar.showMessage(f"开始下载 {len(dlist)} 个", 2000)

    def update_download_progress(self, cur, total, prog):
        self.progress_bar.setFormat(f"下载: {cur}/{total} ({prog}%)")
        self.progress_bar.setValue(prog)

    def download_finished(self, idx, name, succ):
        if succ:
            self.status_bar.showMessage(f"完成: {name}", 1000)
            self.update_search_items_with_downloaded_files()
            self.scan_download_folder()
    def stop_download(self):
        """停止批量下载"""
        if self.download_thread and self.download_thread.isRunning():
            self.download_thread.stop()
            self.status_bar.showMessage("已停止下载", 2000)
            # 等待线程结束
            self.download_thread.wait()
            self.reset_ui_state()
    def select_download_path(self):
        path = QFileDialog.getExistingDirectory(self, "选择目录", self.download_path)
        if path:
            self.download_path = path
            self.path_label.setText(f"📁 {path}")
            self.save_path_to_file(path)
            self.scan_download_folder()

    def show_warning(self, msg):
        QMessageBox.warning(self, "警告", msg)



    def closeEvent(self, event):
        # 如果视频窗口正在全屏，先关闭它
        if self.is_fullscreen:
            self.video_widget.close()
            self.video_widget.setParent(None)
            self.video_widget.deleteLater()
    
       # 停止所有线程
        if hasattr(self, 'search_thread') and self.search_thread.isRunning():
            self.search_thread.terminate()
            self.search_thread.wait()
        if self.download_thread and self.download_thread.isRunning():
            self.download_thread.stop()
            self.download_thread.wait()
        self.player.stop()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    win = MusicDownloaderApp()
    win.show()
    sys.exit(app.exec())
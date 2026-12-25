"""Composite rendered Blender frames and offline Mandarin narration into seven MP4s."""
import argparse
import json
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from chapters import TITLES, CHAPTERS

ROOT = Path(__file__).resolve().parents[1]
FONT = '/System/Library/Fonts/Hiragino Sans GB.ttc'
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FPS, CLIP, SAMPLE = 12, 72, 24000
INK = '#18303D'
DIM = '#4B6374'
PAPER = '#FBFAF6'
SCENES = ('整机', '分件', '支承', '传动', '接线', '行程', '合壳', '操作')


@lru_cache(maxsize=40)
def font(n, heavy=False):
    return ImageFont.truetype(FONT, n, index=2 if heavy else 0)


def voice(path, text):
    subprocess.run(['say', '-v', 'Tingting', '-r', '225', '-o', str(path), text], check=True)
    cmd = [FFMPEG, '-v', 'error', '-i', str(path), '-ar', str(SAMPLE), '-ac', '1', '-f', 's16le']
    audio = subprocess.check_output(cmd+['-'])
    speed = len(audio)/(2*SAMPLE*5.46)
    if speed > 1:
        audio = subprocess.check_output(cmd+['-af', 'atempo=%.6f' % speed, '-'])
    data = np.frombuffer(audio, dtype='<i2')
    if not (.8*SAMPLE < len(data) < 5.68*SAMPLE and max(abs(data)) > 1200):
        raise ValueError(f'Check narration: {text}')
    return (b'\0'*(SAMPLE//2)+audio).ljust(12*SAMPLE, b'\0')


def board(number, chapter, batch):
    title, category, slug, dark, light = TITLES[number-1]
    strong, accent = '#'+dark, '#'+light
    head, first, second, vo = CHAPTERS[number-1][chapter]
    plate = Image.new('RGB', (1536, 864), PAPER)
    draw = ImageDraw.Draw(plate)

    def write(x, y, s, size, ink=INK, bold=False, limit=550):
        while draw.textlength(s, font=font(size, bold)) > limit:
            size -= 1
        if size < 18:
            raise ValueError(s)
        draw.text((x, y), s, font=font(size, bold), fill=ink, anchor='lm')

    draw.rounded_rectangle((630, 28, 1508, 769), 42, '#EEF2F4')
    draw.ellipse((790, 120, 1338, 668), fill=accent)
    draw.rounded_rectangle((58, 53, 302, 101), 24, strong)
    write(79, 78, f'PAW LAB   /   0{number}', 24, PAPER, True, 202)
    write(329, 78, slug+'   ·   R1', 23, strong, True)
    write(61, 161, title+'    /    '+category, 28, DIM)
    write(61, 265, '%02d' % (chapter+1), 66, strong, True)
    draw.line((175, 241, 175, 289), fill=accent, width=5)
    write(201, 265, SCENES[chapter], 35, strong, True)
    write(56, 361, head, 55, INK, True, 542)
    for i, s in enumerate((first, second)):
        y = 472+i*66
        draw.ellipse((62, y-5, 73, y+6), fill=strong)
        write(90, y, s, 30, INK, False, 511)
    draw.rounded_rectangle((56, 630, 594, 741), 24, accent)
    hint = ['三维试制说明，不是实拍', '只试印配合件，再打全套', '先断电，再动手', '检查轴向间隙与防脱',
            '按说明书接线，图中省略线束', '运动示意，不是实测速度', '合盖前确认线束没有被夹', '仅限空场台架，异常立即断电'][chapter]
    write(80, 663, f'工位提示     /     {batch} 件打印件', 20, strong, True)
    write(80, 706, hint, 25, INK, False, 491)
    write(657, 66, 'BLENDER   /   3D 装配示意', 21, DIM)
    write(56, 802, vo, 27, INK, True, 1290)
    return plate


def frame(plate, path, number, idx):
    result = plate.copy()
    with Image.open(path) as im:
        if im.size != (864, 864) or im.mode != 'RGBA':
            raise ValueError(path)
        ob = im.resize((726, 726), Image.Resampling.LANCZOS)
        result.paste(ob, (706, 38), ob)
    d = ImageDraw.Draw(result)
    strong = '#'+TITLES[number-1][3]
    d.text((1478, 802), f'00:{idx//FPS:02d} / 00:48', font=font(22), fill=DIM, anchor='rm')
    for i in range(8):
        x = 58+179*i
        d.rounded_rectangle((x, 837, x+168, 844), 3, '#DCE3E7')
        length = min(168, round(168*(idx+1-CLIP*i)/CLIP))
        if length > 0:
            d.rounded_rectangle((x, 837, x+length, 844), 3, strong)
    return result


def browser_video(folder, scratch):
    subprocess.run([FFMPEG, '-v', 'error', '-y', '-i', str(folder/'operation.mp4'),
                    '-vf', 'scale=1280:720', '-c:v', 'libvpx', '-deadline', 'good',
                    '-cpu-used', '4', '-threads', '6', '-b:v', '1500k', '-crf', '13',
                    '-g', '36', '-c:a', 'libvorbis', '-q:a', '5', str(scratch/(folder.name+'.webm'))],
                   check=True)


def make(number, scratch, proof):
    folder, = ROOT.glob('%02d_*' % number)
    frames = scratch/(folder.name+'-frames')
    data = json.loads((folder/'assembly.json').read_text())
    batch = sum(item['count'] for item in data['parts'].values())
    plates = [board(number, i, batch) for i in range(8)]
    if proof:
        for i, plate in enumerate(plates):
            idx = CLIP*i+40
            shot = frame(plate, frames/('motion_%04d.png' % (idx+1)), number, idx)
            shot.resize((768, 432)).save(scratch/f'{number}-{i}.jpg', quality=92)
        return
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        audio = Path(tmp)/'narration.pcm'
        with audio.open('wb') as track:
            for i, (_, _, _, words) in enumerate(CHAPTERS[number-1]):
                track.write(voice(Path(tmp)/f'{i}.aiff', words))
        cmd = [FFMPEG, '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
               '-s', '1536x864', '-r', str(FPS), '-i', '-', '-f', 's16le', '-ar', str(SAMPLE),
               '-ac', '1', '-i', str(audio), '-c:v', 'libx264', '-crf', '17', '-preset', 'fast',
               '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '96k', '-movflags', '+faststart',
               '-metadata', 'title='+TITLES[number-1][1]+' · 三维装配与操作', str(folder/'operation.mp4')]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
            for idx in range(CLIP*8):
                shot = frame(plates[idx//CLIP], frames/('motion_%04d.png' % (idx+1)), number, idx)
                proc.stdin.write(shot.tobytes())
        if proc.returncode:
            raise subprocess.CalledProcessError(proc.returncode, cmd)
    print(folder.name, 'MP4 with 8 voice cues', flush=True)
    browser_video(folder, scratch)


if __name__ == '__main__':
    args = argparse.ArgumentParser()
    args.add_argument('scratch', type=Path)
    args.add_argument('numbers', type=int, nargs='*', default=list(range(1, 8)))
    args.add_argument('--proof', action='store_true')
    config = args.parse_args()
    for idx in config.numbers:
        make(idx, config.scratch, config.proof)

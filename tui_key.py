import os
import sys
import tty
import termios
import subprocess
import urllib.request
import json

def read_key():
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        ch = sys.stdin.read(1)
        if ch == '\x1b':
            ch2 = sys.stdin.read(1)
            if ch2 == '[':
                ch3 = sys.stdin.read(1)
                if ch3 == 'A': return 'up'
                elif ch3 == 'B': return 'down'
                elif ch3 == 'C': return 'right'
                elif ch3 == 'D': return 'left'
            return 'esc'
    except Exception:
        return None
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
        
    
    if ch.lower() == 'j': return 'down'
    if ch.lower() == 'k': return 'up'
    if ch == 'l': return 'launch'
    if ch == '\n' or ch == '\r': return 'select'
    if ch.lower() == 'h' or ch == '\x7f' or ch == '\x08': return 'back'
    if ch == '\x1b': return 'quit'
    if ch.lower() == 'x': return 'delete'
    if ch.lower() == 'o': return 'open_nemo'
    if ch.lower() == 'd': return 'download'
    if ch.lower() == 's': return 'settings'
    return ch


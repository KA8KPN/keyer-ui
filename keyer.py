#!/usr/bin/python3

import tkinter
import tkinter.ttk
import tkinter.scrolledtext
import threading
import queue
import time
import json

from sys import stdout
import serial
# import io
from morse_to_text import MorseDecoder, MorseEncoder
from math import log, exp

active_transmitter = 1
paddle_mode = None
recording = None
recording_button = None
active_memory = 0
record_button = None

# Memory button.  The configuration for a memory button is the contents of the memory and whatever else needs to be there

class MemoryButton(tkinter.ttk.Button):
    def __init__(self, master, encoder, connection, which, anchor, **kwargs):
        self.stylename = "F%d.TButton" % which
        super(MemoryButton, self).__init__(master, style=self.stylename, **kwargs)
        self.encoder = encoder
        self.connection = connection
        self.which = which
        self.bind('<Button-1>', self.clicked)
        self.bind('<Button-2>', self.c_clicked)
        self.bind('<Button-3>', self.r_clicked)
        self.content = []
        self.content_text = f"Memory {self.which}"
        style = tkinter.ttk.Style()
        style.theme_use('alt')
        style.configure(self.stylename, anchor=anchor)
        self.background_normal = tkinter.ttk.Style().lookup("TButton", "background")
        self.background_active = tkinter.ttk.Style().lookup("TButton", "background", state=["active"])
        self.recording_started = False
        # print(self.text)

    def action_from_code(self, c):
        if 'u' == c:
            return self.key_up
        elif 'd' == c:
            return self.key_down
        else:
            return self.error_thingie

    def save_config(self):
        return {'text':self.content_text[:15], 'morse':[{'code':r['code'], 'time':r['time']} for r in self.content]}

    def restore_config(self, config):
        if False:
            self.content = [{'action':self.key_down, 'code':'d', 'time':10},
                            {'action':self.key_up, 'code':'u', 'time':10},
                            {'action':self.key_down, 'code':'d', 'time':30},
                            {'action':self.key_up, 'code':'u', 'time':10},
                            {'action':self.key_down, 'code':'d', 'time':10},
                            {'action':self.key_up, 'code':'u', 'time':30}]
        else:
            c = config.get('morse', [])
            self.content = [{'action':self.action_from_code(r['code']), 'code':r['code'], 'time':r['time']} for r in config['morse']]
            self.content_text = config.get('text', f"F{self.which}")
            self.config(text = self.content_text)

    def clicked(self, foo):
        print("Clicked")
        global active_memory
        global recording
        active_memory = self.which
        style = tkinter.ttk.Style()
        if recording is None:
            style.configure(self.stylename, background='#00ff00')
            style.map(self.stylename, background=[('active', '#c0ffc0')])
            print("Playing back memory %d" % self.which)
            print(self.content)
            for record in self.content:
                record['action'](record)
            active_memory = 0
            style.configure(self.stylename, background=self.background_normal)
            style.map(self.stylename, background=[('active', self.background_active)])
        else:
            global recording_button
            # This needs to turn the recording off.  I'm not 100% sure how to achieve that.
            if recording_button is None:
                print("Starting the recording of memory %d" % self.which)
                recording_button = self
                style.configure(self.stylename, background="red")
                style.map(self.stylename, background=[('active', 'pink')])
                print("Recording memory %d" % self.which)
                active_memory = self.which
                self.content = []
                self.content_text = ""
            else:
                global record_button
                record_button.stop_recording()
                if active_memory == self.which:
                    self.end_recording()

    def end_recording(self):
        print("Ending the recording of memory %d" % self.which)
        style.configure(self.stylename, background=self.background_normal)
        style.map(self.stylename, background=[('active', self.background_active)])
        # I want to save the config if recording has actually started
        # if it hasn't, I may want to restore the old config
        if self.recording_started:
            # print(f"Setting the button text to {self.content_text}")
            self.config(text = self.content_text[:15])
        self.recording_started = False
        global recording_button
        recording_button = None

    def c_clicked(self, foo):
        print("Center Clicked")
        pass

    def r_clicked(self, foo):
        print("Right Clicked")
        pass

    def key_up(self, record):
        global active_transmitter
        self.connection.key_up(active_transmitter, record['time'])
        pass

    def key_down(self, record):
        global active_transmitter
        self.connection.key_down(active_transmitter, record['time'])
        pass

    def key_input(self, action, length):
        if 'u' == action:
            # Only record the key up action if the key has been down at least once
            if self.recording_started:
                self.content.append({'action':self.key_up,   'code':'u', 'time':int(length)})
        else:
            self.recording_started = True
            self.content.append({'action':self.key_down, 'code':'d', 'time':int(length)})
        # print(self.content)

    def decoded_char(self, c):
        self.content_text = self.content_text + c
        # print(c)

class MemoryButtons(tkinter.ttk.Frame):
    def __init__(self, master, startCount, numButtons, encoder, connection, anchor, **kwargs):
        super(MemoryButtons, self).__init__(master, **kwargs)
        self.columnconfigure(0, weight=1)
        self.buttons = []
        for i in range(numButtons):
            b = MemoryButton(self, encoder, connection, i+startCount, anchor, text=f"Memory {(i+startCount)}")
            self.rowconfigure(i, weight=1)
            b.grid(column=0, row=i, padx=2, pady=2, sticky="nsew")
            self.buttons.append(b)

    def save_config(self):
        response = []
        for button in self.buttons:
            response.append(button.save_config())
        return response

    def restore_config(self, config):
        # This is tricky.  I have to configure the buttons with what's in the config as long as there isn't more config than buttons
        max = len(config)
        count = 0
        for button in self.buttons:
            if count < max:
                button.restore_config(config[count])
                count = count + 1

def changeDropdown(*args):
    global paddle_mode;
    dongle_connect.set_mode(paddle_mode.get())

def reverseCallBack():
    dongle_connect.reverse()
class RecordButton(tkinter.ttk.Button):
    def __init__(self, master, **kwargs):
        self.stylename = "record.TButton"
        super(RecordButton, self).__init__(master, style=self.stylename, text="Record Memory", **kwargs)
        style = tkinter.ttk.Style()
        self.bind('<Button-1>', self.clicked)
        style.theme_use('alt')
        self.background_normal = tkinter.ttk.Style().lookup("TButton", "background")
        self.background_active = tkinter.ttk.Style().lookup("TButton", "background", state=["active"])

    def clicked(self, foo):
        global recording
        style = tkinter.ttk.Style()
        if recording is None:
            print("Record Button Clicked - starting the recording")
            recording = True
            style.configure(self.stylename, background="red")
            style.map(self.stylename, background=[('active', 'pink')])
        else:
            print("Record Button Clicked - stopping the recording")
            self.stop_recording()

    def stop_recording(self):
        global recording
        recording = None
        style.configure(self.stylename, background=self.background_normal)
        style.map(self.stylename, background=[('active', self.background_active)])
        global recording_button
        if recording_button is not None:
            recording_button.end_recording()

class TransmitterButton(tkinter.ttk.Button):
    def __init__(self, master, which, stylename, connection, **kwargs):
        super(TransmitterButton, self).__init__(master, **kwargs)
        self.master = master
        self.which = which
        self.stylename = stylename
        self.connection = connection
        self.bind('<Button-1>', self.clicked)
        self.selected = False

    def save_config(self):
        return self.selected

    def restore_config(self, config):
        if config:
            self.clicked(None)

    def picked(self):
        style.configure(self.stylename, background='#00ff00')
        style.map(self.stylename, background=[('active', '#c0ffc0')])
        global active_transmitter
        self.selected = True
        self.connection.set_transmitter(self.which)
        print("Transmitter %s is now active" % str(self.which+1))
        active_transmitter = self.which
        pass

    def not_picked(self):
        style.map(self.stylename, background=[('active', 'pink')])
        style.configure(self.stylename, background='red')
        self.selected = False
        pass

    def clicked(self, foo):
        self.master.select(self.which)

    def xmitter_num(self):
        return self.which

class TransmitterButtons(tkinter.ttk.Frame):
    def __init__(self, master, connection, **kwargs):
        super(TransmitterButtons, self).__init__(master, relief="groove", **kwargs)
        self.selected_button = None
        self.buttons = []
        global style
        style = tkinter.ttk.Style()
        for i in range(4):
            stylename = "xmit_button%d.TButton" % i
            style.configure(stylename, background='red', relief='sunken')
            style.map(stylename, background=[('active', 'pink')], relief=[('active', 'raised')])
            self.buttons.append(TransmitterButton(self, i, stylename, connection, text="Transmitter\n%d" % (i+1), style=stylename))
        self.buttons[0].grid(padx=10, pady=10, column=0, row=0)
        self.buttons[1].grid(padx=10, pady=10, column=1, row=0)
        self.buttons[2].grid(padx=10, pady=10, column=0, row=1)
        self.buttons[3].grid(padx=10, pady=10, column=1, row=1)
        # self.buttons[self.selected_button].picked()

    def save_config(self):
        response = []
        for button in self.buttons:
            response.append(button.save_config())
        return response

    def restore_config(self, config):
        # This is tricky.  I have to configure the buttons with what's in the config as long as there isn't more config than buttons
        max = len(config)
        count = 0
        for button in self.buttons:
            if count < max:
                button.restore_config(config[count])
            count = count + 1
        pass

    def select(self, which):
        # print("Changing the active from %d to %d" % (self.selected_button, which))
        if which != self.selected_button:
            if self.selected_button is not None:
                self.buttons[self.selected_button].not_picked()
            self.buttons[which].picked()
            self.selected_button = which

    def selected(self):
        return self.selected_button


class PaddleMode(tkinter.ttk.Frame):
    def __init__(self, master, **kwargs):
        super(PaddleMode, self).__init__(master, **kwargs)
        self.left = tkinter.ttk.Label(self, text="Paddle Mode: ")
        options = ["Iambic-A", "Semiautomatic", "Manual"]
        global paddle_mode
        paddle_mode = tkinter.StringVar()
        paddle_mode.set("Iambic-A")
        paddle_mode.trace('w', changeDropdown)
        self.mode = tkinter.OptionMenu(self, paddle_mode, *options)
        self.reverse = tkinter.ttk.Button(self, text="Reverse", command=reverseCallBack)
        self.left.grid(padx=2, column=0, row=1)
        self.mode.grid(padx=2, column=0, row=2)
        self.reverse.grid(padx=2, column=0, row=0)

    def save_config(self):
        # Needs paddle mode
        pass

    def restore_config(self, config):
        # Needs paddle mode
        pass

class Speed(tkinter.ttk.Frame):
    def __init__(self, master, **kwargs):
        super(Speed, self).__init__(master, **kwargs)
        self.wpmPlus = tkinter.ttk.Button(self, text="+")
        self.wpmMinus = tkinter.ttk.Button(self, text="-")
        self.wpm = tkinter.ttk.Label(self, text="18 WPM")
        self.wpmPlus.grid(column=2, row=0)
        self.wpm.grid(column=1, row=0)
        self.wpmMinus.grid(column=0, row=0)

    def save_config(self):
        # Needs speed
        pass

    def restore_config(self, config):
        # Needs speed
        pass

class MiscConfig(tkinter.ttk.Frame):
    def __init__(self, master, connection, **kwargs):
        super(MiscConfig, self).__init__(master, **kwargs)
        self.connection = connection
        self.columnconfigure(0, weight=0)
        self.paddleMode = PaddleMode(self)
        self.paddleMode.grid(row=0, column=0)
        self.xmitters = TransmitterButtons(self, connection, width=2000,  height=100)
        self.xmitters.grid(pady=5, row=1, column=0)
        self.speed = Speed(self)
        self.speed.grid(row=2, column=0)

    def addChar(self, c):
        self.ta.insert("end", c)

    def getout(self, event):
        # print("Char:   '%s'" % event.char)
        # print("Keysym: '%s'" % event.keysym)
        # print("State:  '%s'" % event.state)
        # 0x08 & event.state is ALT
        if (0 != 0x08 & event.state) and ('q' == event.char):
            quit()
        if (16 == 0xfe & event.state):
            xmitter = self.xmitters.selected()
            if event.char.isspace():
                # TODO:  Not repeat the word spaces
                self.connection.key_up(xmitter, 70)
            else:
                try:
                    for i in self.encoder.one_letter(event.char):
                        if ('d' == i['code']):
                            self.connection.key_down(xmitter, i['time'])
                        else:
                            self.connection.key_up(xmitter, i['time'])
                except Exception as e:
                    # print(e)
                    print("Character %s not found" % event.char)
                finally:
                    self.connection.key_up(xmitter, 30)

    def save_config(self):
        config = {}
        config['xmitters'] = self.xmitters.save_config()
        config['paddlemode'] = self.paddleMode.save_config()
        config['speed'] = self.speed.save_config()
        return config

    def restore_config(self, config):
        self.xmitters.restore_config(config['xmitters'])
        self.paddleMode.restore_config(config['paddlemode'])
        self.speed.restore_config(config['speed'])

class Configuration(tkinter.ttk.Frame):
    def __init__(self, master, encoder, connection, **kwargs):
        super(Configuration, self).__init__(master, **kwargs)
        self.encoder = encoder
        self.connection = connection
        self.xmit_queue = xmit_queue
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=0)
        self.columnconfigure(2, weight=1)
        self.left = MemoryButtons(self, 1, 6, encoder, connection, "w")
        self.center = MiscConfig(self, connection)
        self.right = MemoryButtons(self, 7, 6, encoder, connection, "e")
        self.left.grid(row=0, column=0, sticky="nsew")
        self.center.grid(row=0, column=1)
        self.right.grid(row=0, column=2, sticky="nsew")

    def addChar(self, c):
        self.ta.insert("end", c)

    def getout(self, event):
        # print("Char:   '%s'" % event.char)
        # print("Keysym: '%s'" % event.keysym)
        # print("State:  '%s'" % event.state)
        # 0x08 & event.state is ALT
        if (0 != 0x08 & event.state) and ('q' == event.char):
            quit()
        if (16 == 0xfe & event.state):
            xmitter = self.xmitters.selected()
            if event.char.isspace():
                # TODO:  Not repeat the word spaces
                self.connection.key_up(xmitter, 70)
            else:
                try:
                    for i in self.encoder.one_letter(event.char):
                        if ('d' == i['code']):
                            self.connection.key_down(xmitter, i['time'])
                        else:
                            self.connection.key_up(xmitter, i['time'])
                except Exception as e:
                    # print(e)
                    print("Character %s not found" % event.char)
                finally:
                    self.connection.key_up(xmitter, 30)

    def save_config(self):
        config = {}
        config['center'] = self.center.save_config()
        config['left'] = self.left.save_config()
        config['right'] = self.right.save_config()
        return config

    def restore_config(self, config):
        self.left.restore_config(config['left'])
        self.center.restore_config(config['center'])
        self.right.restore_config(config['right'])

# NOTE:  The display I want to configure for is 1024x600 pixels
class mainWindow(tkinter.ttk.Frame):
    def __init__(self, top, encoder, connection, **kwargs):
        super().__init__(top)
        self.encoder = encoder
        self.connection = connection
        self.xmit_queue = xmit_queue
        self.grid(column=0, row=0)
        global record_button
        record_button = RecordButton(self)
        self.recordButton = record_button
        self.recordButton.grid(row=0, column=0)
        top.rowconfigure(0, weight=1)
        top.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=0)
        self.rowconfigure(1, weight=0)
        self.rowconfigure(2, weight=1)
        self.configuration = Configuration(self, encoder, connection)
        self.configuration.grid(row=1, column=0, sticky="nsew")
        self.ta = tkinter.scrolledtext.ScrolledText(self, height=6)
        self.ta.grid(row=2, column=0)
        self.bind_all('<Alt-Key-q>', self.getout)
        self.bind_all('<Key>', self.getout)

    def addChar(self, c):
        self.ta.insert("end", c)

    def getout(self, event):
        # print("Char:   '%s'" % event.char)
        # print("Keysym: '%s'" % event.keysym)
        # print("State:  '%s'" % event.state)
        # 0x08 & event.state is ALT
        if (0 != 0x08 & event.state) and ('q' == event.char):
            quit()
        if (16 == 0xfe & event.state):
            xmitter = self.xmitters.selected()
            if event.char.isspace():
                # TODO:  Not repeat the word spaces
                self.connection.key_up(xmitter, 70)
            else:
                try:
                    for i in self.encoder.one_letter(event.char):
                        if ('d' == i['code']):
                            self.connection.key_down(xmitter, i['time'])
                        else:
                            self.connection.key_up(xmitter, i['time'])
                except Exception as e:
                    # print(e)
                    print("Character %s not found" % event.char)
                finally:
                    self.connection.key_up(xmitter, 30)

    def save_config(self):
        return self.configuration.save_config()

    def restore_config(self, config):
        self.configuration.restore_config(config)

# Note:  If I'm going to allow the system to drive multiple transmitters
# simultaneously, I'm going to have to work out a mechanism for dealing
# with multiple transmit queues, one per transmitter
class xmitThread(threading.Thread):
    def __init__(self, threadId, port, xmit_queue, stopThread):
        threading.Thread.__init__(self)
        self.threadId = threadId
        self.port = port
        self.xmit_queue = xmit_queue
        self.xon = True
        self.stopThread = stopThread
        self.acknowledged = False

    def run(self):
        while not self.stopThread.is_set():
            if self.xon:
                while not self.stopThread.is_set() and not self.acknowledged:
                    time.sleep(0.01)
                item = self.xmit_queue.get()
                self.acknowledged = False
                self.port.write(item)
                # print("Sent     the line '%s'" % item)
            else:
                time.sleep(0.1)

    def pause(self, xmitter):
        # print("Pausing transmitter %d" % xmitter)
        self.xon = False

    def resume(self, xmitter):
        # print("Resuming transmitter %d" % xmitter)
        self.xon = True

    # Means the receiver got the message
    def acknowledge(self):
        # print("message acknowledged")
        self.acknowledged = True


class recvThread(threading.Thread):
    def __init__(self, threadId, port, decoder, xmitter, window, stopThread):  # Add the config
        threading.Thread.__init__(self)
        self.threadId = threadId
        self.port = port
        self.window = window
        self.decoder = decoder
        self.xmitter = xmitter
        self.stopThread = stopThread

    def run(self):
        samples = [log(10) for _ in range(10)]
        while not self.stopThread.is_set():
            line = self.port.readline()
            if not self.stopThread.is_set():
                line = line.decode('ascii').strip().split(':')
                # print("Received the line '%s'" % ':'.join(line))
                # print("The first part is '%s'" % line[0])
                if "" == line[0]:
                    # break
                    pass
                elif 'a' == line[0]:
                    self.xmitter.acknowledge()
                elif 'xon' == line[0]:
                    # print("Receiver attempting to resume the transmitter")
                    self.xmitter.resume(int(line[1]))
                elif 'xoff' == line[0]:
                    # print("Receiver attempting to pause the transmitter")
                    self.xmitter.pause(int(line[1]))
                elif ('u' == line[0] or 'd' == line[0]) and 0 != int(line[2]):
                    global recording_button
                    global paddle_mode;
                    ditDahSplit = 17
                    wordSplit = 45
                    # print(f"paddle_mode = {paddle_mode.get()}")
                    if "Manual" == paddle_mode.get():
                        ditDahSplit = exp(sum(samples)/10.0)
                        wordSplit = int(2.6 * ditDahSplit)
                        ditDahSplit = int(ditDahSplit)
                        print(f"wordSplit = {wordSplit}, ditDahSplit = {ditDahSplit}")
                        sample = float(line[2])
                        if 'd' == line[0] and 0 < int(line[2]):
                            print(f"recording a sample of {sample}")
                            samples = samples[1:] + [log(float(line[2]))]
                    # The timing numbers are going to be 1.72 * the dot time and
                    # 4.5 * the dot time.
                    # For iambic and semiautomatic modes, the dot time is 10.  For
                    # manual mode, the dot time will have to be determined from the
                    # morse that was hand sent and the second number will be 2.6 times
                    # the first one
                    c = self.decoder.one_symbol({"code":line[0], "time":line[2]}, ditDahSplit, wordSplit)
                    if None is not recording_button:
                        recording_button.key_input(line[0], line[2])
                        if c is not None:
                            recording_button.decoded_char(c)
                    if c is not None:
                        self.window.addChar(c)
                        # stdout.write(c)
                        # stdout.flush()
                else:
                    # print("Received the line '%s'" % line)
                    pass


class DongleConnectionProtocol():
    def __init__(self, xmit_queue):
        self.xmit_queue = xmit_queue
        pass

    def key_down(self, xmitter, twitches):
        self.xmit_queue.put(('d:%d:%d\r\n' % (xmitter, twitches)).encode('ascii'))
        print("Sent     the line '%s'" % ('d:%d:%d\r\n' % (xmitter, twitches)))

    def key_up(self, xmitter, twitches):
        self.xmit_queue.put(('u:%d:%d\r\n' % (xmitter, twitches)).encode('ascii'))
        print("Sent     the line '%s'" % ('u:%d:%d\r\n' % (xmitter, twitches)))

    def set_transmitter(self, xmitter):
        self.xmit_queue.put(('t:%d\r\n' % (xmitter)).encode('ascii'))
        print("Sent     the line '%s'" % ('t:%d\r\n' % (xmitter)))

    def set_mode(self, new_mode):
        mode = None
        if "Iambic-A" == new_mode:
            mode = "a"
        elif "Semiautomatic" == new_mode:
            mode = "s"
        elif "Manual" == new_mode:
            mode = "m"
        if mode is not None:
            self.xmit_queue.put(('pm:%s\r\n' % (mode)).encode('ascii'))

    def reverse(self):
        self.xmit_queue.put(('pr\r\n').encode('ascii'))


import argparse

parser = argparse.ArgumentParser(description="Telegraph Keyer User Interface")
parser.add_argument("--ui", help="Run the UI without trying to talk to a keyer", action='store_true')
# parser.add_argument("--serial", nargs='?', help="The serial port to use to talk to the dongle", default="/dev/ttyUSB0")
parser.add_argument("--serial", nargs='?', help="The serial port to use to talk to the dongle", default="COM4")

args = parser.parse_args()

if not args.ui:
    port = serial.Serial(args.serial, 115200, timeout=5, xonxoff=True)
    # sio = io.TextIOWrapper(io.BufferedRWPair(port, port))

xmit_queue = queue.Queue()
dongle_connect = DongleConnectionProtocol(xmit_queue)
decoder = MorseDecoder()
encoder = MorseEncoder(dongle_connect)

top = tkinter.Tk()
top.title = "Memory Keyer"
frame = mainWindow(top, encoder, dongle_connect, padding="3 3 12 12")

try:
    with open('keyer_conf.json', 'r') as cfile:
        frame.restore_config(json.load(cfile))
except FileNotFoundError as e:
    pass

stopThread = threading.Event()

if not args.ui:
    thread1 = xmitThread(1, port, xmit_queue, stopThread)
    thread1.start()
    thread2 = recvThread(1, port, decoder, thread1, frame, stopThread)
    thread2.start()

top.mainloop()

if not args.ui:
    stopThread.set();
    xmit_queue.put(b'')
    thread2.join()
    thread1.join()
    port.close()

with open('keyer_conf.json', 'w') as cfile:
    json.dump(frame.save_config(), cfile)

#!/usr/bin/python3

import json
from morse_to_text import morse_decode_table
from math import log, exp

#
## Okay, I'm going to assume that the first key up time is a short time and
## analyze the sending based upon that.  I will re-evaluate if any of the
## up or down times are less than half of that time.
#

class MorseDecoder:
    def __init__(self):
        self.__decode_state = morse_decode_table

    # The key up and key down symbols, the significant ones from here, are
    def one_symbol(self, parts, ditDatSplit, wordSplit):
        decoded = None
        if 'u' == parts['code']:
            len = int(parts['time'])
            if len > ditDahSplit:
                decoded = self.__decode_state['char']
                if decoded is not None:
                    if len > wordSplit:
                        decoded = decoded + ' '
                self.__decode_state = morse_decode_table
        elif 'd' == parts['code']:
            len = int(parts['time'])
            if len > ditDahSplit:
                self.__decode_state = self.__decode_state['dah']
            else:
                self.__decode_state = self.__decode_state['dit']
            if self.__decode_state is None:
                self.__decode_state = morse_decode_table

        return decoded


with open('keyer_conf.json', 'r', encoding='utf-8') as file:
    data = json.load(file)

    # print(data['left'][0])
    memory = data['left'][0]
    filtered = []
    for step in memory:
        if step['time'] != 0:
            filtered.append(step)
            pass
        pass

    s = 0
    count = 0
    ditDahSplit = None
    wordSplit = None
    for step in filtered:
        if 'd' == step['code']:
            count = count + 1
            s = s + log(step['time'])
    ditDahSplit = exp(s / count)
    wordSplit = 2.6 * ditDahSplit
    print(f"The split is {ditDahSplit}")

    first_key_up = filtered[1]['time']
    decode = MorseDecoder()
    message = ""
    for step in filtered:
        output = decode.one_symbol(step, ditDahSplit, wordSplit)
        if output is not None:
            message = message + output
    print(message)
        

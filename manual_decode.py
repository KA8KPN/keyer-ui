#!/usr/bin/python3

import json
from morse_to_text import MorseDecoder
from math import log, exp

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
        

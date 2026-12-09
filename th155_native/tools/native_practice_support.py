"""Pure physical menu prefix and serializer extracted unchanged from legacy probes.

Keeps the bounded practice runner independent of legacy full-bank generators.
"""

JSON_SERIALIZER = r'''
local json;json=function(v){local t=typeof v;if(t=="null")return "null";if(t=="bool")return v?"true":"false";
 if(t=="integer"||t=="float")return v.tostring();if(t=="string")return "\""+v+"\"";
 local s=t=="array"?"[":"{",comma="";foreach(k,x in v){s+=comma+(t=="array"?"":"\""+k+"\":")+json(x);comma=",";}return s+(t=="array"?"]":"}");};
'''


def make_inputs(mode,arrows,combat_frames,slave_arrows=(),stage_arrows=(),stage_variants=0,spell_arrows=()):
    rows=[]
    codes=dict(right=205,left=203,up=200,down=208)
    def idle(n):rows.extend([bytes(256)]*n)
    def press(code,n=20):
        row=bytearray(256);row[code]=128;rows.append(bytes(row));idle(n)
    idle(150);press(44,299)
    for _ in range(dict(vs_com=1,vs_player=2,practice=4)[mode]):press(208)
    press(44,150)
    # VS_COM has a real title difficulty step before character selection.
    # Moving this confirmation before arrows preserves the no-arrow trace.
    if mode=='vs_com':press(44,90)
    for name in arrows:press(codes[name],90)
    press(44,90)
    # VS_COM also needs the BGM confirmation. The old ten-press prefix
    # relied on the default combat recipe's first b0 to enter the battle;
    # a neutral-leading custom combat suffix therefore never entered.
    for index in range(11):
        if index==1:
            for name in spell_arrows:press(codes[name],90)
        press(44,90)
        if index==1:
            for name in slave_arrows:press(codes[name],90)
        if index==8:
            for name in stage_arrows:press(codes[name],30)
            for _ in range(stage_variants):press(46,30)
    for i in range(combat_frames):
        row=bytearray(256)
        if i%120==0:row[44]=128
        if 30<=i%240<60:row[45]=128
        rows.append(bytes(row))
    return rows

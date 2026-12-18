"""Small deterministic Robin literal codec, not a native PAD validator."""
def literal(value):
    return "$'''"+value.replace('\\','\\\\').replace("'","\\'").replace('"','\\"').replace('%','%%')+"'''"
def literals(text):
    i=0
    while i<len(text):
        start=text.find("$'''",i)
        if start<0:return
        j=start+4;out=[]
        while j<len(text):
            if text.startswith("'''",j):
                yield start,j+3,''.join(out);i=j+3;break
            c=text[j]
            if c=='\\':
                if j+1>=len(text) or text[j+1] not in "\\'\"":raise ValueError('Unknown escape at '+str(j))
                out.append(text[j+1]);j+=2
            elif c=="'" or c=='"':raise ValueError('Unescaped embedded quote at '+str(j))
            elif text.startswith('%%',j):out.append('%');j+=2
            else:out.append(c);j+=1
        else:raise ValueError('Unterminated PAD literal at '+str(start))
def mask(text):
    text=text.split('# [ControlRepository][PowerAutomateDesktop]',1)[0]
    spans=list(literals(text))
    for start,end,value in reversed(spans):text=text[:start]+'LITERAL'+text[end:]
    return text

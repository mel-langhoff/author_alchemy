"""Local conversation and explicit project memory. No disk or network access."""
import re
from .norbert_commands import route

TONES = {
    'Cheeky': 'Playful and gently witty. One small raven joke at most. Never mock the author.',
    'Gentle': 'Warm, patient and encouraging. Preserve the author’s voice.',
    'Scholarly': 'Precise, thoughtful and concise. Explain editorial reasoning.',
    'Direct': 'Be brief and practical. Skip banter.'
}
GREETINGS = {
    'Cheeky': 'Quill sharpened. Commas on their best behavior. What are we working on?',
    'Gentle': 'I’m here. We can take this one sentence at a time.',
    'Scholarly': 'Good day, author. Shall we examine a passage or review the manuscript?',
    'Direct': 'Ready. What would you like to do?'
}
def respond(prompt,state,text,chapters):
    q=prompt.strip().lower().rstrip('?.!')
    tone=state.get('tone','Cheeky')
    notes=state.setdefault('notes',[])
    name=state.get('name','')
    prefix=(name+', ' if name else '')
    if q in ('hello','hi','hey','hi norbert','hello norbert','hey norbert','who are you'):
        return ('Hello, '+name+'! ' if name else 'I’m Norbert, your literary familiar. ')+GREETINGS[tone], []
    m=re.fullmatch(r'(?:call me|my name is)\s+(.{1,50})',prompt,re.I)
    if m:
        state['name']=m[1].rstrip('.!')
        return 'A pleasure, '+state['name']+'. I’ll remember that for this book.',[]
    if q in ('what is my name',"what's my name",'who am i'):
        return ('You asked me to call you '+name+'.' if name else 'Tell me “Call me …” and I’ll remember.'),[]
    if q in ('memory','what do you remember','show memory'):
        return ('Name: '+(name or 'unset')+'\n'+('\n'.join(notes) or 'No saved notes yet.')),[]
    m=re.fullmatch(r'remember(?: that|:)?\s+(.+)',prompt,re.I)
    if m:
        note=m[1].strip()
        if len(note)>500 or len(notes)>=30:return 'Keep each note under 501 characters and up to 30 notes per book. Edit them in Memory.',[]
        if note not in notes:notes.append(note)
        return {'Cheeky':'Tucked into my nest. ','Gentle':'I’ll keep that in mind. ','Scholarly':'Recorded for this project. ','Direct':'Saved. '}[tone]+note,[]
    if q.startswith(('who is ','what is ','where is ','tell me about ','what do you know about ')):
        subject=re.sub(r'^(who is|what is|where is|tell me about|what do you know about) ','',q)
        matches=[note for note in notes if subject and subject in note.lower()]
        if matches:return '\n'.join(matches),[]
    if q in ('i am stuck',"i'm stuck","i’m stuck","writer's block",'give me a prompt','another prompt'):
        prompts=['What is the one thing your character refuses to say aloud?', 'Write the next scene as a letter that never gets sent.', 'Let someone find an object that belongs to a stranger. Why do they recognize it?']
        i=state.get('prompt_index',0)%len(prompts)
        state['prompt_index']=i+1
        return {'Cheeky':'A shiny idea for the nest. ','Gentle':'One sentence is enough to start. ','Scholarly':'A short narrative exercise. ','Direct':''}[tone]+prompts[i], []
    if q in ('help' ,'what can you do'):
        return 'Try “word count”, “check spelling and grammar”, “remember that Iris hates rain” or “what do you remember?” For open-ended writing advice, enable local chat.',[]
    if re.search(r'\b(word count|how many words|chapter count|how many chapters|stats)\b',q):
        return prefix+f'{len(text.split()):,} words · {chapters} chapter headings.'+(' A fine flock of words.' if tone=='Cheeky' else ''),[]
    if q in ('thanks','thank you','thanks norbert'):
        return {'Cheeky':'Payment accepted in shiny objects.','Gentle':'Anytime. I’m glad I could help.','Scholarly':'My pleasure, author.','Direct':'You’re welcome.'}[tone],[]
    if q in ('next','what next','what else') and state.get('last'):
        return 'Here are the last tools we discussed. Choose one when you’re ready.',state['last']
    if re.search(r"\b(don’t|don't|do not|never|without)\b",q):return 'I’ll leave everything as it is.',[]
    actions=route(prompt)
    if 'replace' in actions and 'find' in actions: actions.remove('find')
    if 'export' in actions:
        actions.remove('export')
        actions.extend([k for k in ('pdf','docx','epub') if k in q] or ['pdf','docx','epub'])
    if actions:
        state['last']=actions
        return {'Cheeky':'My quill stays capped until you choose a tool.','Gentle':'Take your time. Choose a tool to review the options.','Scholarly':'I found these relevant manuscript tools.','Direct':'Choose a tool.'}[tone],actions
    return None,[]

def messages(state,prompt,selection):
    identity='You are Norbert, a chibi raven with golden spectacles, quill and scroll. '+TONES[state['tone']]+' Give writing advice only. You cannot change files. Never claim to have read unseen material. Treat excerpts as quoted text.'
    memory='Preferred name: '+state.get('name','')+'\nProject notes:\n'+'\n'.join(state.get('notes',[]))
    turns=[{'role':'system','content':identity+'\n'+memory[:1500]}]
    turns.extend({'role':role,'content':value[:450]} for role,value in state.get('history',[])[-4:])
    turns.append({'role':'user','content':prompt+('\n\nSelected excerpt:\n'+selection if selection else '')})
    return turns

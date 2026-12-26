# -*- coding: utf-8 -*-
"""Chokomana English: alphabet -> picture-word matching -> 4-choice checks.
Run: streamlit run app.py. A single file has the complete frontend embedded.
"""
from __future__ import annotations
import hashlib
import logging
import json
import re
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

APP_VERSION='1.9.13'
SOURCE_APP='english'
# A medal is an observed result, not proof of full skill mastery. Older
# attempts keep the earlier criteria; the policy version is written at start.
MEDAL_POLICY_VERSION=4
MEDAL_PERCENT={'gold':90,'silver':80,'bronze':70}
def medal_minimum(total, percentage):
 return (total*percentage+99)//100
def cm_grade(correct,total):
    if type(correct) is not int or type(total) is not int or total<1 or not 0<=correct<=total:return 'white'
    if total<=10:return 'gold' if correct==total else 'silver' if correct==total-1 else 'bronze' if correct==total-2 else 'white'
    return 'gold' if correct*10>=total*9 else 'silver' if correct*10>=total*8 else 'bronze' if correct*10>=total*7 else 'white'

def medal_grade(score,total,policy=MEDAL_POLICY_VERSION,is_voice=False):
 if policy>=4:return cm_grade(score,total)
 if total<=0:return 'white'
 if policy==1:
  # Historical rules unchanged.
  return 'gold' if score==total else 'silver' if score*100>=80*total else 'bronze' if score*100>=60*total else 'white'
 if policy>=3 and is_voice:
  # Completing every item earns bronze, even if ASR cannot recognize speech.
  # Recognition is not a reliable acoustic pronunciation score.
  if score>=medal_minimum(total,90):return 'gold'
  if score>=medal_minimum(total,70):return 'silver'
  return 'bronze'
 for grade,pct in MEDAL_PERCENT.items():
  if score>=medal_minimum(total,pct):return grade
 return 'white'

LEVELS={'beginner':('はじめて',1)}
GROUPS={'animals':'どうぶつ','colors':'いろ','foods':'たべもの','transport':'のりもの','nature':'しぜん','numbers':'かず'}
WORD_DATA={
 'animals':'cat|ねこ|🐱;dog|いぬ|🐶;bird|とり|🐦;fish|さかな|🐟',
 'colors':'red|あか|🔴;blue|あお|🔵;yellow|きいろ|🟡;green|みどり|🟢',
 'foods':'apple|りんご|🍎;banana|バナナ|🍌;bread|パン|🍞;milk|ぎゅうにゅう|🥛',
 'transport':'train|でんしゃ|🚃;car|くるま|🚗;bus|バス|🚌;bike|じてんしゃ|🚲',
 'nature':'sun|たいよう|☀️;moon|つき|🌙;star|ほし|⭐;rain|あめ|🌧️',
 'numbers':'one|いち|1️⃣;two|に|2️⃣;three|さん|3️⃣;four|よん|4️⃣'}
W=[]
for group,raw in WORD_DATA.items():
 for token in raw.split(';'):
  en,ja,picture=token.split('|');W.append(dict(key=en,en=en,ja=ja,emoji=picture,group=group))
LETTERS=['ABCDEF','GHIJKL','MNOPQR','STUVWX','YZ']
CAT={}
for i,letters in enumerate(LETTERS):
 key='alphabet_'+str(i+1)
 CAT[key]=(f'アルファベット {letters[0]}〜{letters[-1]}','おとを きいて、おおもじと こもじを みよう','🔤','字','じ',len(letters),len(letters)*24)
for group,label in GROUPS.items():
 CAT['matching_'+group]=(f'{label}の えと ことば','えと えいごを せんで つなごう','🧩','結','けつ',4,230)
 CAT['quiz_'+group]=(f'{label}の 4たく','おぼえた ことばを 4たくで たしかめよう','✅','確','かく',8,220)

def choices(options,right,seed):
 d={x['id']:x for x in options}
 if right not in d:raise ValueError('missing correct choice')
 out=list(d.values());out.sort(key=lambda x:hashlib.sha256((seed+x['id']).encode()).hexdigest())
 return out

def question(kind,key,prompt,cue,speech,options,correct,hint,explanation,family,skill,assessment='automatic',stage='quiz',exposure_before=False):
 return dict(question_id=f'english.{kind}.beginner.{key}',category_id=kind,difficulty_id='beginner',
  skill_ids=[skill],question_family_id=family,related_material_id='english.material.'+key,
  passage_id=None,speech_text=speech,prompt=prompt,cue=cue,options=options,correct_option_id=correct,
  hint=hint,explanation=explanation,assessment_method=assessment,learning_stage=stage,
  answer_hidden_before_response=not exposure_before)

QUESTIONS=[]
for i,letters in enumerate(LETTERS):
 for letter in letters:
  QUESTIONS.append(question('alphabet_'+str(i+1),letter.lower(),
   'おとを きいて、もじを みよう。',dict(mode='letter',text=letter,small=letter.lower()),
   letter,[dict(id='seen',text='おとを きいたよ')],None,
   'おおもじ と こもじ を みくらべよう。',f'{letter} と {letter.lower()} は おなじ もじだよ。',
   'alphabet:letter','english.alphabet.letter','guided_exposure','alphabet',True))
for group,label in GROUPS.items():
 words=[w for w in W if w['group']==group]
 for index,w in enumerate(words):
  pair=words[(index//2)*2:(index//2+1)*2]
  opts=[dict(id=x['key'],text=x['en'],speak=x['en']) for x in pair]
  QUESTIONS.append(question('matching_'+group,w['key'],
    'えと ことばを せんで つなごう。',dict(mode='picture',emoji=w['emoji'],label=''),w['en'],opts,w['key'],
    'えと おとを もういちど たしかめよう。',f'{w["emoji"]} は {w["en"]} だよ。',
    'matching:'+group,'english.matching.'+group,'automatic','matching',True))
  sound_opts=choices([dict(id=x['key'],text=x['ja'],emoji=x['emoji']) for x in words],w['key'],'sound:'+w['key'])
  QUESTIONS.append(question('quiz_'+group,w['key']+'_sound',
    'えいごを きいて、あう えを えらぼう。',dict(mode='audio',text='おとを きこう'),w['en'],sound_opts,w['key'],
    'もういちど ゆっくり きいてみよう。',f'{w["en"]} は {w["ja"]} だよ。',
    'quiz:listen:'+group,'english.quiz.listening.'+group,'automatic','quiz',False))
  word_opts=choices([dict(id=x['key'],text=x['en'],speak=x['en']) for x in words],w['key'],'picture:'+w['key'])
  QUESTIONS.append(question('quiz_'+group,w['key']+'_picture',
    'この えを えいごで なんていう？',dict(mode='picture',emoji=w['emoji'],label=''),'',word_opts,w['key'],
    'おぼえた えいごを おもいだそう。',f'{w["emoji"]} は {w["en"]} だよ。',
    'quiz:picture:'+group,'english.quiz.vocabulary.'+group,'automatic','quiz',False))

# New speaking-first courses. Keep all legacy menu/question IDs intact so
# older local events can still be uploaded and completed without silent loss.
VOICE_LETTERS={'alphabet_6':'ABCDEFGHIJKLMN','alphabet_7':'OPQRSTUVWXYZ'}
for kind,letters in VOICE_LETTERS.items():
 CAT[kind]=(f'アルファベット {letters[0]}〜{letters[-1]}',
            'おとを きいて、マイクで はつおんしよう','🔤','字','じ',len(letters),len(letters)*25)
 for letter in letters:
  QUESTIONS.append(question(kind,letter.lower(),'きいて まねして はなそう',
   dict(mode='letter',text=letter,small=letter.lower()),letter,
   [dict(id='speech_ok',text='にんしき できた'),dict(id='speech_mismatch',text='にんしき できなかった'),dict(id='speech_unverified',text='ききとり みかくにん')],
   'speech_ok','おとを もういちど きいて、はっきり いってみよう。',
   f'{letter} の なまえを いってみよう。','alphabet:voice_letter','english.alphabet.speech',
   'automatic','alphabet',True))

EXTRA_WORD_DATA={
 'animals':'lion|ライオン|🦁;elephant|ぞう|🐘;rabbit|うさぎ|🐰;bear|くま|🐻;monkey|さる|🐵;horse|うま|🐴',
 'colors':'black|くろ|⚫;white|しろ|⚪;pink|ピンク|🩷;orange|オレンジいろ|🟠;purple|むらさき|🟣;brown|ちゃいろ|🟤',
 'foods':'egg|たまご|🥚;rice|ごはん|🍚;cheese|チーズ|🧀;cake|ケーキ|🍰;pear|なし|🍐;carrot|にんじん|🥕',
 'transport':'airplane|ひこうき|✈️;boat|ボート|⛵;taxi|タクシー|🚕;truck|トラック|🚚;ship|ふね|🚢;helicopter|ヘリコプター|🚁',
 'nature':'snow|ゆき|❄️;tree|き|🌳;flower|はな|🌸;cloud|くも|☁️;mountain|やま|⛰️;river|かわ|🏞️',
 'numbers':'five|ご|5️⃣;six|ろく|6️⃣;seven|なな|7️⃣;eight|はち|8️⃣;nine|きゅう|9️⃣;ten|じゅう|🔟',
}
ALL_WORDS=list(W)
for group,raw in EXTRA_WORD_DATA.items():
 for token in raw.split(';'):
  en,ja,picture=token.split('|');ALL_WORDS.append(dict(key=en,en=en,ja=ja,emoji=picture,group=group))
assert len(ALL_WORDS)==60 and len({w['en'] for w in ALL_WORDS})==60
for group,label in GROUPS.items():
 words=[w for w in ALL_WORDS if w['group']==group]
 assert len(words)==10
 CAT['matching10_'+group]=(f'{label}の えと たんご','えと えいごを つなごう','🧩','結','けつ',10,460)
 CAT['quiz10_'+group]=(f'{label}の 4たく','えいごと えを 4たくで たしかめよう','✅','確','かく',10,390)
 for i,w in enumerate(words):
  distractors=[words[(i+2)%10],words[(i+5)%10]]
  pair=[dict(id=x['key'],text=x['en']) for x in [w,*distractors]]
  opts=choices(pair,w['key'],'matching10:'+w['key'])
  QUESTIONS.append(question('matching10_'+group,w['key'],
   'えと たんごを つなごう。',dict(mode='picture',emoji=w['emoji'],label=''),w['en'],opts,w['key'],
   'おとを きいて、ことばを えらぼう。',f'{w["emoji"]} は {w["en"]} だよ。',
   'matching:picture_word_v2:'+group,'english.matching.'+group,'automatic','matching',False))
  picks=[w,words[(i+3)%10],words[(i+6)%10],words[(i+8)%10]]
  if i%2==0:
   options=choices([dict(id=x['key'],text=x['ja'],emoji=x['emoji']) for x in picks],w['key'],'quiz10s:'+w['key'])
   cue=dict(mode='audio',text='おとを きこう');speech=w['en'];prompt='きこえた えいごは どの え？'
  else:
   options=choices([dict(id=x['key'],text=x['en']) for x in picks],w['key'],'quiz10p:'+w['key'])
   cue=dict(mode='picture',emoji=w['emoji'],label='');speech='';prompt='この えの えいごを えらぼう。'
  QUESTIONS.append(question('quiz10_'+group,w['key'],prompt,cue,speech,options,w['key'],
   'おとと えを もういちど たしかめよう。',f'{w["emoji"]} は {w["en"]} だよ。',
   'quiz:picture_sound_v2:'+group,'english.quiz.vocabulary.'+group,'automatic','quiz',False))
CAT['speech_words']=('ランダム たんご 10もん','えいごを よんで こえで こたえよう','🎤','声','せい',10,390)
for w in ALL_WORDS:
 QUESTIONS.append(question('speech_words',w['key'],
  'この たんごを えいごで よんでみよう。',dict(mode='written',text=w['en'],emoji=w['emoji'],picture_label=w['ja'],picture_group=w['group']),'',
  [dict(id='speech_ok',text='にんしき できた'),dict(id='speech_mismatch',text='にんしき できなかった'),dict(id='speech_unverified',text='ききとり みかくにん')],
  'speech_ok','はつおんを もういちど ためしてみよう。',f'{w["en"]} を いってみよう。',
  'speech:random_word','english.speaking.word','automatic','speech',True))

# Two-picture listening: the English sentence is heard before the answer is shown.
CAT['sentence_listen_1']=('えいごの ぶんを きいて えらぼう','みじかい えいごを きいて、えを 2つから えらぶ','🔊','聴','ちょう',10,420)
SENTENCE_SCENES=[('cat_box', 'The cat is on the box.', 'cat_on_box', 'cat_under_box', 'ねこが はこの うえに いるよ。'), ('dog_table', 'The dog is under the table.', 'dog_under_table', 'dog_on_table', 'いぬが テーブルの したに いるよ。'), ('red_apple', 'The apple is red.', 'red_apple', 'green_apple', 'りんごは あかいよ。'), ('blue_car', 'The car is blue.', 'blue_car', 'red_car', 'くるまは あおいよ。'), ('two_birds', 'I see two birds.', 'two_birds', 'three_birds', 'とりが 2わ いるよ。'), ('yellow_bus', 'The bus is yellow.', 'yellow_bus', 'blue_bus', 'バスは きいろいよ。'), ('sun_cloud', 'The sun is above the cloud.', 'sun_above_cloud', 'moon_above_cloud', 'くもの うえに たいようが あるよ。'), ('red_balloons', 'I see two red balloons.', 'red_balloons', 'blue_balloons', 'あかい ふうせんが 2こ あるよ。'), ('rabbit_tree', 'The rabbit is next to the tree.', 'rabbit_tree', 'rabbit_house', 'うさぎは きの となりに いるよ。'), ('fish_water', 'The fish is in the water.', 'fish_in_water', 'fish_out_water', 'さかなが みずの なかに いるよ。')]
for index,(item,spoken,correct_scene,other_scene,explain) in enumerate(SENTENCE_SCENES):
 options=choices([dict(id=correct_scene,text='え 1',scene=correct_scene),dict(id=other_scene,text='え 2',scene=other_scene)],correct_scene,'sentence_v1:'+item)
 QUESTIONS.append(question('sentence_listen_1',item,'おとを きいて、あう えを えらぼう',
  dict(mode='audio_sentence',text='みじかい えいご'),spoken,options,correct_scene,
  'もういちど きいてみよう。',explain,
  'sentence_listening:'+item,'english.listening.sentence', 'automatic','listening',False))
QUESTION_BY_ID={q['question_id']:q for q in QUESTIONS}
# 2026-12-18：4たく（quiz）の問題は、出すたびにまちがいの選択肢を同じグループのことばから選び直し、並びもランダムにする。
# そのため、記録の検査では「同じ問題の種類（question_family_id）・同じ形の選択肢」のことば全体を選べる範囲とする。
def _option_shape(o):return tuple(sorted(k for k in o if k!='id'))
OPTION_POOL={}
for _q in QUESTIONS:
 if _q['category_id'].startswith('quiz') and _q['assessment_method']=='automatic' and len(_q['options'])>=3:
  _shape=_option_shape(_q['options'][0])
  OPTION_POOL[_q['question_id']]={o['id'] for x in QUESTIONS if x['question_family_id']==_q['question_family_id']
                                  for o in x['options'] if _option_shape(o)==_shape}
def allowed_option_ids(q):return OPTION_POOL.get(q['question_id']) or {c['id'] for c in q['options']}
assert len(QUESTIONS)==len(QUESTION_BY_ID)==314
MENUS=[]
for kind,(label,description,emoji,stamp,reading,count,seconds) in CAT.items():
 pool=[q for q in QUESTIONS if q['category_id']==kind]
 stage='listening' if kind.startswith('sentence_') else ('alphabet' if kind.startswith('alphabet_') else ('matching' if kind.startswith('matching') else ('quiz' if kind.startswith('quiz') else 'speech')))
 is_legacy=(kind.startswith('alphabet_') and int(kind.split('_')[1])<6) or kind.startswith('matching_') or kind.startswith('quiz_')
 assert len(pool)>=count
 if stage=='alphabet':
  idx=int(kind.split('_')[1]);depends=[];prerequisite_skills=[]
  suggested_prior=[f'english.alphabet_{idx-1}.beginner'] if idx>1 and idx!=6 else []
 elif stage=='matching':
  depends=[];prerequisite_skills=[];suggested_prior=['english.alphabet_6.beginner']
 elif stage=='listening':
  depends=[];prerequisite_skills=[];suggested_prior=['english.matching10_animals.beginner']
 elif stage=='quiz':
  group=kind.split('_',1)[1]
  if kind.startswith('quiz10_'):
   group=kind.split('quiz10_',1)[1];ref='matching10_'+group
  else:ref='matching_'+group
  depends=['english.'+ref+'.beginner'];prerequisite_skills=['english.matching.'+group];suggested_prior=depends
 else:
  depends=['english.alphabet_6.beginner'];prerequisite_skills=[];suggested_prior=depends
 if stage=='alphabet':
  next_ids=(['english.speech_words.beginner','english.alphabet_7.beginner'] if kind=='alphabet_6' else
            ['english.speech_words.beginner'] if kind=='alphabet_7' else [])
 elif stage=='matching':next_ids=['english.quiz10_'+kind.split('matching10_',1)[1]+'.beginner'] if kind.startswith('matching10_') else []
 else:next_ids=[]
 MENUS.append(dict(menu_id=f'english.{kind}.beginner',label=label,category_id=kind,category_label=label,
  description=description,emoji=emoji,stamp_char=stamp,reading=reading,difficulty_id='beginner',difficulty_order=1,
  learning_stage=stage,progression_group_id=f'english.{stage}',skill_ids=sorted({s for q in pool for s in q['skill_ids']}),
  prerequisite_skill_ids=prerequisite_skills,requires_menu_ids=depends,recommended_previous_menu_ids=suggested_prior,
  selection_policy='learner_choice',planned_question_count=count,question_count=count,
  available_question_count=len(pool),estimated_duration_ms=seconds*1000,duration_basis='provisional',
  duration_rationale='学習開始時の仮の時間。実施履歴によって後で調整する。',
  next_menu_ids=next_ids,age_min=None,age_max=None,age_basis=None,launch_url=None,supports_direct_launch=False,
  selection_instructions=['英語アプリを開く',label+'を選ぶ','開始する'],
  presentation_mode=('voice_alphabet' if kind in ('alphabet_6','alphabet_7') else
                     'single_matching10' if kind.startswith('matching10_') else
                     'voice_random10' if stage=='speech' else 'two_picture_listening' if stage=='listening' else 'standard'),
  is_active=not is_legacy))
# An observable ASR gold medal is a gate, not a phonetic mastery claim.
for _menu in MENUS:
 if _menu['learning_stage'] in ('matching','quiz','listening'):
  _menu['unlock_requirements']={'all_best_grade_gold':['english.alphabet_6.beginner','english.alphabet_7.beginner','english.speech_words.beginner'], 'measurement':'browser_asr_near_match_not_pronunciation_score'}
  _menu['prerequisite_skill_ids']=[]
# Publish per-course rules for the chokomana catalog consumer.
for menu in MENUS:
 is_voice=menu['presentation_mode'] in ('voice_alphabet','voice_random10')
 menu['medal_criteria']={
  'policy_version':MEDAL_POLICY_VERSION,
  'basis':'voice_completion_and_asr_recognized_including_retries' if is_voice else (
      'first_response_correct' if menu['learning_stage']!='alphabet' else 'unscored_guided_exposure'),
  'total_questions':menu['planned_question_count'],
  'gold_min':medal_minimum(menu['planned_question_count'],90),
  'silver_min':medal_minimum(menu['planned_question_count'],70),
  'bronze_min':0 if is_voice else medal_minimum(menu['planned_question_count'],50),
  'below_bronze':'bronze_on_completion' if is_voice else 'white',
  'note':'音声は全問の練習完了で銅。銀・金はマイクの認識数に基づきます。発音の正確さの採点ではありません。' if is_voice else '最初の回答で採点します。'
 }
import copy
LEGACY_MENU_BY_ID={m['menu_id']:copy.deepcopy(m) for m in MENUS}
for m in MENUS:
 old=m['planned_question_count'];n=(old*2+2)//3
 m['planned_question_count']=m['question_count']=n
 m['estimated_duration_ms']=round(m['estimated_duration_ms']*n/old)
 if m['category_id']=='speech_words':m['label']=m['category_label']='ランダム たんご 7もん'
 m['medal_criteria'].update(policy_version=4,total_questions=n,gold_min=n if n<=10 else medal_minimum(n,90),silver_min=max(0,n-1) if n<=10 else medal_minimum(n,80),bronze_min=max(0,n-2) if n<=10 else medal_minimum(n,70),below_bronze='white',note='10問以下は全問正解で金、1問ちがいで銀、2問ちがいで銅。')
MENU_BY_ID={m['menu_id']:m for m in MENUS}
CONTENT_VERSION='english-'+hashlib.sha256(json.dumps(dict(menus=MENUS,questions=QUESTIONS),ensure_ascii=False,sort_keys=True).encode()).hexdigest()[:16]
CATALOG_ROWS=[]
for m in MENUS:
 CATALOG_ROWS.append(dict(schema_version=1,source_app=SOURCE_APP,entry_type='menu',entry_id=m['menu_id'],content_version=CONTENT_VERSION,payload=m))
for skill in sorted({s for q in QUESTIONS for s in q['skill_ids']}):
 CATALOG_ROWS.append(dict(schema_version=1,source_app=SOURCE_APP,entry_type='skill',entry_id=skill,content_version=CONTENT_VERSION,
  payload=dict(skill_id=skill,label=skill.split('.')[-1],progression_group_id='english.'+skill.split('.')[1])))
for q in QUESTIONS:
 CATALOG_ROWS.append(dict(schema_version=1,source_app=SOURCE_APP,entry_type='question',entry_id=q['question_id'],content_version=CONTENT_VERSION,
  payload=dict(question_id=q['question_id'],question_family_id=q['question_family_id'],related_material_id=q['related_material_id'],
   passage_id=None,skill_ids=q['skill_ids'],assessment_method=q['assessment_method'],choice_ids=[c['id'] for c in q['options']],
   correct_answer_spec=dict(choice_id=q['correct_option_id']),category_id=q['category_id'],difficulty_id=q['difficulty_id'],learning_stage=q['learning_stage'])))

def now():return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def valid_uuid(x):return str(uuid.UUID(str(x)))
def device_hash(x):
 if not isinstance(x,str) or not re.fullmatch('[a-f0-9]{64}',x):raise ValueError('端末IDが不正です')
 return hashlib.sha256(('english:'+x).encode()).hexdigest()
def https(x):
 p=urlparse(x)
 return bool(p.scheme=='https' and p.netloc and not p.username and not p.password)
def server_client(url,key):
 from supabase import create_client
 return create_client(url,key)
def claim_identity(client,device,ticket=None):
 dh=device_hash(device)
 if ticket:
  if not isinstance(ticket,str) or not 24<=len(ticket)<=256:raise PermissionError('起動チケットが不正です')
  result=client.rpc('english_claim_launch_v1',dict(p_device_hash=dh,p_ticket_hash=hashlib.sha256(ticket.encode()).hexdigest())).execute().data
  return valid_uuid(result),True
 rows=client.table('english_device_links').select('profile_id').eq('device_hash',dh).limit(1).execute().data
 if not rows:
  client.table('english_device_links').upsert(dict(device_hash=dh,profile_id=str(uuid.uuid4())),on_conflict='device_hash',ignore_duplicates=True).execute()
  rows=client.table('english_device_links').select('profile_id').eq('device_hash',dh).limit(1).execute().data
 if not rows:raise RuntimeError('端末の紐づけを確認できません')
 return valid_uuid(rows[0]['profile_id']),True

# 「えいごの ぶんを きいて えらぼう」は いちばん上のコース。4たく（quiz10）を ぜんぶ 金メダルに するまで 鍵を かける。
# 教材の版（CONTENT_VERSION）を変えないよう、版と台帳を作ったあとで画面用のメニューにだけ加える
# （版が変わると、本体でこれまでの英語の記録が別の版あつかいになるため）。
_QUIZ10_IDS=[m['menu_id'] for m in MENUS if m['category_id'].startswith('quiz10_') and m.get('is_active') is not False]
for _menu in MENUS:
 if _menu['learning_stage']=='listening':
  _menu['unlock_requirements']={**_menu['unlock_requirements'],
   'all_best_grade_gold':_menu['unlock_requirements']['all_best_grade_gold']+_QUIZ10_IDS}

def publish_catalog(client,url=None):
 for start in range(0,len(CATALOG_ROWS),150):
  batch=[]
  for original in CATALOG_ROWS[start:start+150]:
   row=dict(original)
   if row['entry_type']=='menu':row['payload']=dict(row['payload'],launch_url=url if url and https(url) else None)
   batch.append(row)
  client.table('chokomana_learning_catalog').upsert(batch,on_conflict='source_app,entry_type,entry_id,content_version',ignore_duplicates=True,default_to_null=False).execute()

def list_history(client,profile):
 result=[];offset=0
 while offset<2000:
  rows=client.table('english_attempts').select('payload').eq('profile_id',profile).order('started_at',desc=True).range(offset,offset+199).execute().data or []
  result.extend(x['payload'] for x in rows)
  if len(rows)<200:break
  offset+=len(rows)
 return result

def menu_for_attempt(menu_id,policy=4):
 return (MENU_BY_ID if policy>=4 else LEGACY_MENU_BY_ID).get(menu_id)

def calculate_summary(raw):
 if not isinstance(raw,dict):raise ValueError('記録が不正です')
 menu=menu_for_attempt(raw.get('menu_id'),raw.get('medal_policy_version',1))
 if not menu:raise ValueError('メニューが存在しません')
 attempt=valid_uuid(raw['attempt_id']);response=raw.get('responses')
 if not isinstance(response,list) or len(response)>menu['planned_question_count']:raise ValueError('回答数が不正です')
 seen=set();clean=[];correct=0;objective=0;spoken=0;medal_points=0;unverified_count=0
 policy=raw.get('medal_policy_version',1)
 if type(policy) is not int or policy not in (1,2,3,MEDAL_POLICY_VERSION):raise ValueError('メダル採点規則の版が不正です')
 for a in response:
  q=QUESTION_BY_ID.get(a.get('question_id'))
  if not q or f"english.{q['category_id']}.{q['difficulty_id']}"!=menu['menu_id'] or q['question_id'] in seen:raise ValueError('問題が一致しません')
  seen.add(q['question_id']);selected=a.get('selected')
  if selected not in allowed_option_ids(q):raise ValueError('選択肢が不正です')
  first=None
  if q['assessment_method']=='automatic' and selected!='speech_unverified':
   objective+=1;first=(selected==q['correct_option_id']);correct+=int(first)
  else:spoken+=int(selected=='seen')
  # Speech is practice: a later successful recognition on this item counts
  # toward the medal, while the *first* answer remains unchanged for learning analysis.
  is_voice=menu['presentation_mode'] in ('voice_alphabet','voice_random10')
  retries=a.get('reanswers') or []
  if not isinstance(retries,list):raise ValueError('再回答が不正です')
  allowed=allowed_option_ids(q)
  if any(not isinstance(r,dict) or r.get('selected') not in allowed for r in retries):raise ValueError('再回答が不正です')
  recognized=selected=='speech_ok' or any(r['selected']=='speech_ok' for r in retries)
  medal_points+=int(recognized if is_voice else first is True)
  unverified_count+=int(is_voice and not recognized and selected=='speech_unverified')
  clean.append(dict(question_id=q['question_id'],selected=selected,first_is_correct=first,
   skill_ids=q['skill_ids'],family_id=q['question_family_id'],support_before_response=a.get('support_before_response') or {},
   answer_latency_ms=a.get('answer_latency_ms'),reanswers=a.get('reanswers') or []))
 status=raw.get('status')
 if status not in ('completed','in_progress','abandoned','interrupted'):raise ValueError('実施状況が不正です')
 if status=='completed' and len(clean)!=menu['planned_question_count']:raise ValueError('完了の回答数が不正です')
 grade='white'
 if status=='completed' and len(clean)==menu['planned_question_count']:
  if policy in (2,3,MEDAL_POLICY_VERSION):
   grade=medal_grade(medal_points,menu['planned_question_count'],policy,menu['presentation_mode'] in ('voice_alphabet','voice_random10'))
  elif objective==len(clean) and objective:
   grade=medal_grade(correct,objective,1)
 return dict(attempt_id=attempt,menu_id=menu['menu_id'],category_id=menu['category_id'],difficulty_id=menu['difficulty_id'],
  content_version=CONTENT_VERSION,status=status,started_at=raw['started_at'],finished_at=raw.get('finished_at'),
  responses=clean,first_correct_count=correct,objective_count=objective,self_report_success_count=spoken,
  answered_count=len(clean),planned_question_count=menu['planned_question_count'],grade=grade,
  medal_policy_version=policy,medal_count=medal_points if policy in (2,3,MEDAL_POLICY_VERSION) else correct,
  unverified_count=unverified_count,
  duration_ms=max(0,int(raw.get('duration_ms') or 0)),timing_quality=raw.get('timing_quality') or 'unknown')

def normalize_events(events,profile,content_version=CONTENT_VERSION,app_version=APP_VERSION):
 if not isinstance(events,list) or len(events)>100 or len(json.dumps(events,ensure_ascii=False).encode())>262144:raise ValueError('送信イベントが不正です')
 allowed={'session_started','item_presented','response_submitted','support_used','time_interval_closed','session_paused','session_resumed','session_ended','learning_activity'}
 out=[]
 for raw in events:
  p=raw.get('payload')
  if raw.get('event_type') not in allowed or not isinstance(p,dict):raise ValueError('イベントが不正です')
  q=QUESTION_BY_ID.get(raw['question_id']) if raw.get('question_id') else None
  if raw.get('question_id') and not q:raise ValueError('問題が教材にありません')
  event_type=raw['event_type'];p=dict(p)
  if event_type=='session_started':
   m=menu_for_attempt(p.get('menu_id'),p.get('medal_policy_version',1))
   if not m or p.get('category_id')!=m['category_id'] or p.get('difficulty_id')!=m['difficulty_id'] or p.get('planned_question_count')!=m['planned_question_count']:
    raise ValueError('メニューの記録が一致しません')
  if event_type in ('item_presented','response_submitted') and (not q or not raw.get('occurrence_id')):raise ValueError('出題記録が不正です')
  if event_type=='item_presented':
   chosen_order=sorted(p.get('choice_order') or [])
   expected_order=sorted(c['id'] for c in q['options'])
   legacy_voice_order=sorted(['speech_ok','speech_mismatch']) if q['category_id'] in ('alphabet_6','alphabet_7','speech_words') and content_version!=CONTENT_VERSION else []
   varied=q['question_id'] in OPTION_POOL and len(chosen_order)==len(q['options']) and len(set(chosen_order))==len(chosen_order) and set(chosen_order)<=OPTION_POOL[q['question_id']] and q['correct_option_id'] in chosen_order
   if chosen_order!=expected_order and chosen_order!=legacy_voice_order and not varied:raise ValueError('選択肢が一致しません')
   p.update(skill_ids=q['skill_ids'],question_family_id=q['question_family_id'],related_material_id=q['related_material_id'],passage_id=None)
  if event_type=='response_submitted':
   chosen=(p.get('response_value') or {}).get('choice_id')
   if chosen not in allowed_option_ids(q):raise ValueError('回答が不正です')
   if p.get('response_index') not in (1,2,3):raise ValueError('再回答回数が不正です')
   is_auto=q['assessment_method']=='automatic'
   if chosen=='speech_unverified':
    p.update(is_correct=None,assessment_method='unassessed',correctness_basis='asr_not_verified_v2',
      input_method='manual_next',response_status='skipped',self_report_success=None)
   else:
    p.update(is_correct=(chosen==q['correct_option_id'] if is_auto else None),assessment_method=q['assessment_method'],
     correctness_basis=('browser_asr_child_friendly_text_v3' if app_version==APP_VERSION else 'browser_asr_text_match_v1' if content_version!=CONTENT_VERSION else 'browser_asr_approximate_text_v2') if
       (q['learning_stage']=='speech' or (q['learning_stage']=='alphabet' and q['assessment_method']=='automatic')) else
       'catalog_exact_choice_v1' if is_auto else 'self_or_parent_confirmation',
     input_method=('browser_speech_recognition' if q['learning_stage']=='speech' or
      (q['learning_stage']=='alphabet' and q['assessment_method']=='automatic') else
      'tap_to_connect' if q['learning_stage']=='matching' else 'choice') if is_auto else 'guided_exposure',response_status='answered',
     self_report_success=chosen=='seen' if not is_auto else None)
  if event_type=='time_interval_closed' and p.get('timing_quality')=='complete':
   ex=p.get('excluded_ms') or {};elapsed=p.get('elapsed_ms');active=p.get('active_ms')
   if type(elapsed) is not int or type(active) is not int or active<0 or active+sum(ex.get(k,0) for k in ('hidden','explicit_pause','blocking_wait'))!=elapsed:
    raise ValueError('時間が一致しません')
  if event_type=='session_ended' and p.get('status') not in ('completed','abandoned','interrupted'):raise ValueError('終了状態が不正です')
  occurred=raw['occurred_at']
  if not isinstance(occurred,str) or not occurred.endswith('Z'):raise ValueError('UTC日時が不正です')
  parsed=datetime.fromisoformat(occurred.replace('Z','+00:00'))
  if abs((datetime.now(timezone.utc)-parsed).total_seconds())>86400*7:raise ValueError('端末時刻を確認してください')
  record=dict(schema_version=1,event_id=valid_uuid(raw['event_id']),profile_id=profile,source_app=SOURCE_APP,
   app_version=app_version,content_version=content_version,attempt_id=valid_uuid(raw['attempt_id']),
   occurrence_id=valid_uuid(raw['occurrence_id']) if raw.get('occurrence_id') else None,
   question_id=raw.get('question_id'),segment_id=valid_uuid(raw['segment_id']),
   sequence=int(raw['sequence']),occurred_at=occurred,event_type=event_type,payload=p)
  record['event_hash']=hashlib.sha256(json.dumps(record,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
  out.append(record)
 if len({r['event_id'] for r in out})!=len(out):raise ValueError('イベントIDが重複しています')
 return out

def validated_completion(client,profile,summary):
 rows=client.table('chokomana_learning_events').select('event_type,question_id,occurrence_id,payload').eq('profile_id',profile).eq('source_app',SOURCE_APP).eq('attempt_id',summary['attempt_id']).execute().data or []
 menu=menu_for_attempt(summary['menu_id'],summary.get('medal_policy_version',1))
 starts=[r for r in rows if r['event_type']=='session_started' and r['payload'].get('menu_id')==menu['menu_id']]
 ends=[r for r in rows if r['event_type']=='session_ended' and r['payload'].get('status')=='completed']
 if not ends:return False
 if len(starts)!=1 or len(ends)!=1 or ends[0]['payload'].get('answered_count')!=menu['planned_question_count']:
  raise ValueError('完了ログが一致しません')
 presents=[r for r in rows if r['event_type']=='item_presented' and r['payload'].get('parent_occurrence_id') is None]
 roots={r['occurrence_id']:r for r in presents}
 if len(roots)!=menu['planned_question_count'] or len({r['payload'].get('position') for r in presents})!=len(roots):raise ValueError('出題が不足しています')
 firsts=[r for r in rows if r['event_type']=='response_submitted' and r['payload'].get('response_index')==1]
 if len(firsts)!=len(roots) or len({r['occurrence_id'] for r in firsts})!=len(roots):raise ValueError('初回回答が不足しています')
 expected={x['question_id']:x['selected'] for x in summary['responses']}
 if len(expected)!=len(firsts):raise ValueError('回答問題の重複があります')
 points=0
 for x in firsts:
  root=roots.get(x['occurrence_id'])
  if not root or root['question_id']!=x['question_id'] or expected.get(x['question_id'])!=(x['payload'].get('response_value') or {}).get('choice_id'):
   raise ValueError('初回回答が一致しません')
  points+=int(x['payload'].get('is_correct') is True)
 if points!=summary['first_correct_count']:raise ValueError('正答数が一致しません')
 policy=summary.get('medal_policy_version',1)
 if policy!=starts[0]['payload'].get('medal_policy_version',1):
  raise ValueError('採点規則の版が一致しません')
 if policy in (2,3,MEDAL_POLICY_VERSION):
  voice=menu['presentation_mode'] in ('voice_alphabet','voice_random10')
  if voice:
   verified=set()
   for e in rows:
    root=roots.get(e['occurrence_id'])
    if not root or root['question_id']!=e['question_id']:continue
    p=e['payload'] or {}
    if (e['event_type']=='response_submitted' and (p.get('response_value') or {}).get('choice_id')=='speech_ok'
      and p.get('is_correct') is True):verified.add(e['occurrence_id'])
    elif (e['event_type']=='learning_activity' and p.get('activity')=='speech_recognition_extra'
      and p.get('recognized') is True):verified.add(e['occurrence_id'])
   awarded=len(verified)
  else:awarded=points
  if awarded!=summary['medal_count']:raise ValueError('メダルの判定数が学習ログと一致しません')
  if medal_grade(awarded,menu['planned_question_count'],policy,voice)!=summary['grade']:
   raise ValueError('メダル等級が一致しません')
 return True

def repair_duplicate_presentations(client,profile,attempt_id,events):
 """2026-12-10修正: 以前の版は「もどる」→「つぎへ」で、出題済みの番号にもう一度出題記録を作っていた。
 その記録はSupabaseの一意制約（cm_event_root_position）で拒否され、端末の未送信記録が先へ進めなくなる。
 端末に残っている記録は、最初の出題に寄せて保存する。2回目の出題記録は保存せず、受け取り済みとして返す。"""
 if not isinstance(events,list) or not events:return events,[]
 rows=(client.table('chokomana_learning_events').select('occurrence_id,question_id,payload')
  .eq('profile_id',profile).eq('source_app',SOURCE_APP).eq('attempt_id',attempt_id)
  .eq('event_type','item_presented').execute().data or [])
 by_pos={};by_question={}
 for r in rows:
  p=r.get('payload') or {}
  if p.get('parent_occurrence_id') is None and r.get('occurrence_id'):
   by_pos.setdefault(str(p.get('position')),str(r['occurrence_id']))
   by_question.setdefault(r.get('question_id'),str(r['occurrence_id']))
 known=set(by_pos.values());remap={};dropped=[];out=[]
 for e in events:
  if not isinstance(e,dict):out.append(e);continue
  p=e.get('payload') if isinstance(e.get('payload'),dict) else {}
  occ=str(e['occurrence_id']) if e.get('occurrence_id') else None
  if e.get('event_type')=='item_presented' and occ and p.get('parent_occurrence_id') is None:
   first=by_pos.get(str(p.get('position')))
   if first and first!=occ:
    remap[occ]=first
    if e.get('event_id'):dropped.append(str(e['event_id']))
    continue
   by_pos.setdefault(str(p.get('position')),occ);by_question.setdefault(e.get('question_id'),occ);known.add(occ)
  elif occ in remap:
   e=dict(e,occurrence_id=remap[occ])
  elif occ and occ not in known and e.get('question_id') in by_question:
   # 2回目の出題記録が前回の送信で取り除かれた後に届いた、その出題への回答など。
   e=dict(e,occurrence_id=by_question[e['question_id']])
  out.append(e)
 return out,dropped

def save_records(client,profile,device,events,raw_summary):
 if claim_identity(client,device)[0]!=profile:raise PermissionError('学習者が一致しません')
 summary=calculate_summary(raw_summary)
 events,dropped_ids=repair_duplicate_presentations(client,profile,summary['attempt_id'],events)
 # Older interrupted lessons may have already written part of their event stream.
 # Use that original immutable event version for the rest of the same attempt.
 previous=(client.table('chokomana_learning_events').select('content_version,app_version')
  .eq('profile_id',profile).eq('source_app',SOURCE_APP).eq('attempt_id',summary['attempt_id'])
  .limit(20).execute().data or [])
 versions={(x['content_version'],x['app_version']) for x in previous}
 if len(versions)>1:raise ValueError('同じ学習内で教材の版が一致しません')
 prior_content,prior_app=next(iter(versions)) if versions else (CONTENT_VERSION,APP_VERSION)
 summary['content_version']=prior_content
 validated=normalize_events(events,profile,prior_content,prior_app)
 if any(x['attempt_id']!=summary['attempt_id'] for x in validated):raise ValueError('実施IDが不一致です')
 if validated:
  olds=client.table('chokomana_learning_events').select('event_id,event_hash').in_('event_id',[x['event_id'] for x in validated]).execute().data or []
  lookup={x['event_id']:x['event_hash'] for x in olds}
  if any(lookup.get(x['event_id'],x['event_hash'])!=x['event_hash'] for x in validated):raise ValueError('イベントIDの内容が異なります')
  client.table('chokomana_learning_events').upsert(validated,on_conflict='event_id',ignore_duplicates=True,default_to_null=False).execute()
 completed=validated_completion(client,profile,summary) if summary['status']=='completed' else False
 state=dict(summary,status=summary['status'] if summary['status']!='completed' or completed else 'in_progress')
 old=client.table('english_attempts').select('status').eq('attempt_id',summary['attempt_id']).limit(1).execute().data
 if not(old and old[0]['status']=='completed' and state['status']!='completed'):
  row=dict(attempt_id=summary['attempt_id'],profile_id=profile,menu_id=summary['menu_id'],
   category_id=summary['category_id'],difficulty_id=summary['difficulty_id'],content_version=summary['content_version'],
   started_at=summary['started_at'],finished_at=summary['finished_at'] if state['status']=='completed' else None,
   status=state['status'],duration_ms=state['duration_ms'],payload=state)
  client.table('english_attempts').upsert(row,on_conflict='attempt_id').execute()
 stamped=False
 if completed:
  m=menu_for_attempt(summary['menu_id'],summary.get('medal_policy_version',1))
  medal=dict(profile_id=profile,source_app=SOURCE_APP,attempt_id=summary['attempt_id'],
   category_key=m['category_id'],category_label=m['category_label'],stamp_char=m['stamp_char'],reading=m['reading'],
   difficulty=m['difficulty_id'],correct_count=summary['medal_count'],total_count=m['planned_question_count'],
   grade=summary['grade'],finished_at=summary['finished_at'] or now())
  client.table('chokomana_stamps').upsert(medal,on_conflict='profile_id,source_app,attempt_id',ignore_duplicates=True).execute()
  rows=client.table('chokomana_stamps').select('attempt_id').eq('profile_id',profile).eq('source_app',SOURCE_APP).eq('attempt_id',summary['attempt_id']).limit(1).execute().data
  stamped=bool(rows)
  if not stamped:raise RuntimeError('メダルの保存を確認できません')
 return dict(event_ids=[e['event_id'] for e in validated]+dropped_ids,summary=summary,medal_saved=stamped)



# マイクの音声処理（エコー除去・雑音除去・自動音量調整）は使わない。Androidでは処理を入れると通話用のマイクに
# 切り替わり、声が極端に小さく録音される（2026-12-08 ことばのテストで確認：処理あり最大-39dB／なし-6.5dB）。
MIC_RAW_OLD = "getUserMedia({audio:true});const mime="
MIC_RAW_NEW = "getUserMedia({audio:{echoCancellation:false,noiseSuppression:false,autoGainControl:false}});const mime="


def _cm_parent_question_frontend(frontend):
    """親への質問（2026-12-26）：「これ難しい」の横に「これを知りたい」を足す。
    どちらも同じ仕組みで、みまもりの「親への質問」に届く。知りたいのほうは、問題の情報に cm_kind='know' を付けて送る。"""
    def swap(old, new):
        nonlocal frontend
        assert frontend.count(old) == 1, 'parent question anchor: ' + old[:50]
        frontend = frontend.replace(old, new, 1)
    # 送る：種類ごとに別のお知らせとして数える（同じ問題で両方押せる）。
    swap("async function report(provided=null){", "async function report(provided=null,kind=''){")
    swap("const k=key(c);if(data.sent[k]||data.pending.some(x=>x.key===k))return true;",
         "const k=key(c)+(kind?'|'+kind:'');if(data.sent[k]||data.pending.some(x=>x.key===k))return true;")
    swap("question_label:clean(c.question_label||c.question_id,4000),snapshot};",
         "question_label:clean(c.question_label||c.question_id,4000),snapshot:kind?{...snapshot,cm_kind:kind}:snapshot};")
    # ボタン：2つめを足す。
    swap("stableBar.append(b,msg);",
         "const b2=document.createElement('button');b2.type='button';b2.className=a.buttonClass||'';b2.dataset.cmKind='know';b2.innerHTML='これを<ruby>知<rt>し</rt></ruby>りたい';"
         "b2.setAttribute('aria-label','この問題のことを知りたいとおうちの人に知らせる');"
         "b2.onclick=()=>{const selected=context();if(selected)report(selected,'know')};stableBar.append(b,b2,msg);")
    # 押したあとの表示：ボタンごとに「送った・送る前」を見る。
    swap("const k=c?key(c):'',b=stableBar.querySelector('button'),pending=owner&&c&&data.pending.find(x=>x.key===k),sent=owner&&c&&data.sent[k];\n"
         "  b.disabled=!c||!!(pending||sent);const pressed=sent||pending?'true':'false';if(b.getAttribute('aria-pressed')!==pressed)b.setAttribute('aria-pressed',pressed);",
         "const k=c?key(c):'';let pending=null,sent=false;\n"
         "  for(const b of stableBar.querySelectorAll('button')){const kk=k+(b.dataset.cmKind?'|'+b.dataset.cmKind:''),p=owner&&c&&data.pending.find(x=>x.key===kk),s=owner&&c&&data.sent[kk];"
         "b.disabled=!c||!!(p||s);const pressed=s||p?'true':'false';if(b.getAttribute('aria-pressed')!==pressed)b.setAttribute('aria-pressed',pressed);if(p&&!pending)pending=p;if(s)sent=true}")
    swap("const text=sent?'おしらせしたよ。':pending?(pending.error||'つながったら 自動で送るよ。'):",
         "const text=pending?(pending.error||'つながったら 自動で送るよ。'):sent?'おしらせしたよ。':")
    swap(".cm-difficult-bar{box-sizing:border-box!important;display:grid!important;grid-template-columns:max-content minmax(0,1fr)!important;",
         ".cm-difficult-bar{box-sizing:border-box!important;display:grid!important;grid-template-columns:max-content max-content minmax(0,1fr)!important;")
    return frontend


def _mic_raw_frontend(frontend):
    assert frontend.count(MIC_RAW_OLD) == 1, 'mic recorder hook'
    frontend = frontend.replace(MIC_RAW_OLD, MIC_RAW_NEW, 1)
    warm = 'getUserMedia({audio:true});stream.getTracks()'
    if frontend.count(warm) == 1:
        frontend = frontend.replace(warm, 'getUserMedia({audio:{echoCancellation:false,noiseSuppression:false,autoGainControl:false}});stream.getTracks()', 1)
    return frontend

# ── 親への質問：親と一緒に問題を開いたときの「説明」と金メダル（2026-12-26） ─────────────────
# みまもりの「親への質問」（これ難しい／これを知りたい）から問題を開いたとき（確認モード）だけ動く。
# 1) 問題を出す前に「どこが難しかった？／何を知りたい？」と聞き、子どもが声で答える（声を文字にして、うまく説明できたかをAIが判定）。
# 2) 問題が終わったら金メダル：「質」（親に質問した）は必ず、「説」（うまく説明できた）は 1) で合格したとき。合わせて2つ。
# 判定とメダルの記録は Supabase の chokomana-parent-question が行う（同じ質問でわたすのは1回だけ。声と文は保存しない）。
# 「親と学習しようリスト」から開いた問題では何もしない。問題そのものは、これまでどおり記録しない。
CM_PARENT_QUESTION_JS = r"""<script>
(function(){
 if(!window.CM_PREVIEW||window.cmParentQuestion)return;
 const API='https://keewulninyoeylgflshb.supabase.co/functions/v1/chokomana-parent-question';
 const S={};
 const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const ruby=s=>esc(s).replace(/\{([^|{}]+)\|([^{}]+)\}/g,'<ruby>$1<rt>$2</rt></ruby>');
 const plain=s=>String(s??'').replace(/\{([^|{}]+)\|[^{}]+\}/g,'$1');
 async function call(body,ms){
  const r=await fetch(API,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:AbortSignal.timeout(ms)});
  const out=await r.json().catch(()=>({}));if(!r.ok||!out.ok)throw Error(out.error||'');return out}
 function say(text){try{const u=new SpeechSynthesisUtterance(plain(text));u.lang='ja-JP';speechSynthesis.cancel();speechSynthesis.speak(u)}catch(e){}}
 function quiet(){try{speechSynthesis.cancel()}catch(e){}}
 let styled=false;
 function css(){if(styled)return;styled=true;const st=document.createElement('style');st.textContent=
  'html.cm-pq-active .cm-preview-end{display:none!important}'+
  'html.cm-pq-active #cmPqIntro#cmPqIntro{display:block!important}'+
  '#cmPqIntro{box-sizing:border-box;max-width:640px;margin:12px auto;padding:16px 14px;border:2px solid #e2c56d;border-radius:16px;background:#fffdf4;color:#24231f;text-align:center;font-family:inherit}'+
  '#cmPqIntro h2{margin:0 0 8px;font-size:22px;line-height:2}'+
  '#cmPqIntro rt,#cmPqMedals rt{font-size:.5em}'+
  '#cmPqIntro .cm-pq-label{margin:0 0 8px;padding:8px 10px;border-radius:10px;background:#f3efe2;font-size:15px;line-height:1.6;text-align:left;white-space:pre-wrap;overflow-wrap:anywhere}'+
  '#cmPqIntro .cm-pq-sub{margin:0 0 10px;font-size:15px;line-height:2}'+
  '#cmPqIntro .cm-pq-state{min-height:34px;margin:6px 0;font-size:17px;font-weight:700;line-height:2;color:#2f6c5c}'+
  '#cmPqIntro .cm-pq-said{margin:8px 0;padding:8px 10px;border:1px solid #cfd9d5;border-radius:10px;background:#fff;text-align:left}'+
  '#cmPqIntro .cm-pq-said small{display:block;font-size:12px;color:#52645d;line-height:2}'+
  '#cmPqIntro .cm-pq-said p{margin:0;font-size:18px;line-height:2;overflow-wrap:anywhere}'+
  '#cmPqIntro .cm-pq-actions{display:flex;flex-wrap:wrap;gap:10px;justify-content:center;margin:10px 0 6px}'+
  '#cmPqIntro .cm-pq-btn{box-sizing:border-box;min-height:54px;padding:8px 18px;border:2px solid #2f6c5c;border-radius:14px;background:#fff;color:#2f6c5c;font-family:inherit;font-size:18px;font-weight:700;line-height:1.8;cursor:pointer}'+
  '#cmPqIntro .cm-pq-btn.primary{background:#2f6c5c;color:#fff}'+
  '#cmPqIntro .cm-pq-skip{margin-top:6px;padding:6px 10px;border:0;background:none;color:#6b6b6b;font-family:inherit;font-size:13px;line-height:2;text-decoration:underline;cursor:pointer}'+
  '#cmPqMedals{margin:14px auto 4px;text-align:center}'+
  '#cmPqMedals .cm-pq-get{margin:0 0 8px;font-size:22px;font-weight:700;line-height:2;color:#8a5a00}'+
  '#cmPqMedals .cm-pq-row{display:flex;gap:18px;justify-content:center;flex-wrap:wrap}'+
  '#cmPqMedals figure{margin:0;width:132px}'+
  '#cmPqMedals .cm-pq-medal{display:flex;flex-direction:column;align-items:center;justify-content:center;width:92px;height:92px;margin:0 auto 4px;border-radius:50%;border:4px solid #b98900;background:radial-gradient(circle at 32% 28%,#fff6c2,#f2c230 58%,#c8930a);box-shadow:0 2px 6px rgba(0,0,0,.25);color:#5b3d00}'+
  '#cmPqMedals .cm-pq-medal ruby{font-size:40px;font-weight:700;line-height:1.1}'+
  '#cmPqMedals .cm-pq-medal rt{font-size:12px;font-weight:400}'+
  '#cmPqMedals figcaption{font-size:14px;line-height:2;color:#24231f}';
  document.head.append(st)}
 const toB64=blob=>new Promise((ok,ng)=>{const f=new FileReader();f.onload=()=>ok(String(f.result).split(',')[1]||'');f.onerror=()=>ng(Error());f.readAsDataURL(blob)});

 // 問題を出す前に、説明を聞く。終わったら（説明しないで進むときも）start() を1回だけ呼ぶ。
 async function before(id,start,opts){
  opts=opts||{};const s=S[id]||(S[id]={});
  const fit=()=>{try{opts.resize&&opts.resize()}catch(e){}try{window.dispatchEvent(new Event('resize'))}catch(e){}};
  let box=null,done=false,current=null;
  const go=()=>{if(done)return;done=true;if(current)current.cancel();quiet();if(box)box.remove();document.documentElement.classList.remove('cm-pq-active');fit();start()};
  if(!s.info){try{s.info=await call({action:'start',id},12000)}catch(e){s.info=null}}
  // 親への質問ではない・通信できない・「説」をもう持っている → そのまま問題へ。
  if(!s.info||!s.info.question||(s.info.medals&&s.info.medals.explain)||s.token)return go();
  css();
  const know=s.info.kind==='know';
  const Q=know?'この{問題|もんだい}で、{何|なに}を{知|し}りたい？':'この{問題|もんだい}は、どこが{難|むずか}しかった？';
  box=document.createElement('section');box.id='cmPqIntro';box.dataset.cmText='off';
  box.innerHTML='<h2>'+ruby(Q)+'</h2><p class="cm-pq-label"></p>'+
   '<p class="cm-pq-sub">'+ruby('{声|こえ}で{教|おし}えてね。うまく{説明|せつめい}できたら、{金|きん}メダルを1つもらえるよ。')+'</p>'+
   '<div class="cm-pq-state" role="status" aria-live="polite"></div><div class="cm-pq-said" hidden></div><div class="cm-pq-actions"></div>'+
   '<button type="button" class="cm-pq-skip">'+ruby('{説明|せつめい}しないで{問題|もんだい}へ')+'</button>';
  box.querySelector('.cm-pq-label').textContent=String(s.info.label||'');
  box.querySelector('.cm-pq-skip').onclick=go;
  try{(opts.mount||(c=>document.body.prepend(c)))(box)}catch(e){document.body.prepend(box)}
  document.documentElement.classList.add('cm-pq-active');
  const state=box.querySelector('.cm-pq-state'),said=box.querySelector('.cm-pq-said'),actions=box.querySelector('.cm-pq-actions');
  const button=(text,fn,cls)=>{const b=document.createElement('button');b.type='button';b.className='cm-pq-btn'+(cls?' '+cls:'');b.innerHTML=ruby(text);b.onclick=fn;return b};
  const show=(lines,buttons)=>{state.innerHTML=[].concat(lines).filter(Boolean).map(ruby).join('<br>');actions.replaceChildren(...buttons);fit()};
  const talk=()=>button('🎤 {話|はな}す',record,'primary'),again=()=>button('🎤 もう{一度|いちど}{話|はな}す',record,'primary'),next=cls=>button('{問題|もんだい}へ{進|すす}む',go,cls);
  const idle=()=>show('',[talk(),button('🔊 もう{一度|いちど}{聞|き}く',()=>say(Q))]);

  async function judge(blob){
   show('{考|かんが}えているよ…（{声|こえ}を{文字|もじ}にしているよ）',[]);
   let out;
   try{out=await call({action:'judge',id,audio:await toB64(blob),mime:blob.type||''},70000)}
   catch(e){if(done)return;return show(e&&e.message?e.message:'うまく{聞|き}き{取|と}れなかったよ。もう{一度|いちど}{話|はな}してね。',[again(),next()])}
   if(done)return;
   if(!out.heard)return show('{声|こえ}が{聞|き}こえなかったよ。もう{一度|いちど}{話|はな}してね。',[again(),next()]);
   said.hidden=false;said.innerHTML='<small>'+ruby('きみの{説明|せつめい}')+'</small><p>'+ruby(out.transcript||'')+'</p>';
   if(out.explained){
    s.token=out.token||null;say((out.reply||'')+'　よく説明できたね。');
    show(['⭕ '+(out.reply||'よく{説明|せつめい}できたね！'),'{問題|もんだい}が{終|お}わったら「{説|せつ}」の{金|きん}メダルをもらえるよ。'],[next('primary')]);
   }else{
    say(out.reply||'もう少しくわしく教えてね。');
    show([out.reply||'もう{少|すこ}しくわしく{教|おし}えてね。'],[again(),next()]);
   }
  }

  async function record(){
   if(current)return;quiet();
   const MR=window.MediaRecorder;
   if(!MR||!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia)return show('この{画面|がめん}ではマイクを{使|つか}えないよ。',[next('primary')]);
   let stream;
   // マイクの音声処理（エコー除去・雑音除去・自動音量調整）は使わない（ほかの録音と同じ設定）。
   try{stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:false,noiseSuppression:false,autoGainControl:false}})}
   catch(e){return show('マイクを{使|つか}えなかったよ。マイクを{許可|きょか}してから、もう{一度|いちど}{押|お}してね。',[talk(),next()])}
   if(done){stream.getTracks().forEach(t=>t.stop());return}
   const type=['audio/webm;codecs=opus','audio/webm','audio/mp4','audio/ogg;codecs=opus'].find(t=>{try{return MR.isTypeSupported(t)}catch(e){return false}})||'';
   let rec;
   try{rec=new MR(stream,type?{mimeType:type,audioBitsPerSecond:32000}:undefined)}
   catch(e){stream.getTracks().forEach(t=>t.stop());return show('{録音|ろくおん}を{始|はじ}められなかったよ。',[talk(),next()])}
   const chunks=[];let voiced=false,ended=false,cancelled=false,ctx=null,frame=0,timer=0;
   const stop=manual=>{if(ended)return;ended=true;if(manual)voiced=true;clearTimeout(timer);cancelAnimationFrame(frame);try{rec.stop()}catch(e){}};
   rec.ondataavailable=e=>{if(e.data&&e.data.size)chunks.push(e.data)};
   rec.onstop=()=>{stream.getTracks().forEach(t=>t.stop());try{ctx&&ctx.close()}catch(e){}current=null;
    if(cancelled||done)return;
    if(!voiced||!chunks.length)return show('{声|こえ}が{聞|き}こえなかったよ。もう{一度|いちど}{話|はな}してね。',[again(),next()]);
    judge(new Blob(chunks,{type:rec.mimeType||type||'audio/webm'}))};
   // 話し終わったら自動で止める：声が出たあと、静かな時間が1.8秒つづいたら終わり。
   try{
    ctx=new (window.AudioContext||window.webkitAudioContext)();
    const an=ctx.createAnalyser();an.fftSize=1024;ctx.createMediaStreamSource(stream).connect(an);
    const buf=new Float32Array(an.fftSize);let floor=0,n=0,quietAt=0;const t0=performance.now();
    const tick=()=>{if(ended)return;an.getFloatTimeDomainData(buf);let sum=0;for(let i=0;i<buf.length;i++)sum+=buf[i]*buf[i];
     const rms=Math.sqrt(sum/buf.length),now=performance.now();
     if(now-t0<400){floor=(floor*n+rms)/(n+1);n++}
     else if(rms>Math.max(.006,floor*3)){voiced=true;quietAt=0}
     else if(voiced){quietAt=quietAt||now;if(now-quietAt>1800)return stop(false)}
     else if(now-t0>10000)return stop(false);
     frame=requestAnimationFrame(tick)};
    tick();
   }catch(e){voiced=true}
   try{rec.start()}catch(e){stream.getTracks().forEach(t=>t.stop());try{ctx&&ctx.close()}catch(e2){}return show('{録音|ろくおん}を{始|はじ}められなかったよ。',[talk(),next()])}
   timer=setTimeout(()=>stop(false),25000);
   current={cancel(){cancelled=true;stop(false)}};
   show(['{聞|き}いているよ…','{話|はな}し{終|お}わると、{自動|じどう}で{止|と}まるよ。'],[button('{話|はな}し{終|お}わった',()=>stop(true),'primary')]);
  }
  idle();say(Q);
 }

 // 問題が終わったとき：金メダルをわたして、終わりの画面（.cm-preview-end）に見せる。
 async function after(id,opts){
  opts=opts||{};const s=S[id]||(S[id]={});
  if(s.info&&!s.info.question)return;
  const draw=()=>{const host=document.querySelector('.cm-preview-end');if(!host||!s.result)return;
   const old=host.querySelector('#cmPqMedals');if(old)old.remove();
   const got=s.result.awarded||[];if(!got.length)return;css();
   const d=document.createElement('div');d.id='cmPqMedals';d.dataset.cmText='off';
   d.innerHTML='<p class="cm-pq-get">'+ruby('{金|きん}メダルを '+got.length+'つ ゲット！')+'</p><div class="cm-pq-row">'+
    got.map(m=>'<figure><span class="cm-pq-medal"><ruby>'+esc(m.char)+'<rt>'+esc(m.reading)+'</rt></ruby></span><figcaption>'+
     ruby(m.key==='explain'?'うまく{説明|せつめい}できた':'{親|おや}に{質問|しつもん}できた')+'</figcaption></figure>').join('')+'</div>';
   host.append(d);try{opts.resize&&opts.resize()}catch(e){}try{window.dispatchEvent(new Event('resize'))}catch(e){}};
  if(s.result)return draw();
  if(s.finishing)return;s.finishing=true;
  try{s.result=await call({action:'finish',id,token:s.token||null},15000)}catch(e){s.finishing=false;return}
  if((s.result.awarded||[]).length)say('金メダルを'+s.result.awarded.length+'つゲット！');
  draw();
 }
 window.cmParentQuestion={before,after};
})();
</script>"""


CM_PREVIEW_HEAD_JS = r"""<script>
// 確認モード（みまもりの「むずかしい」から開いたとき）。この画面では端末にも記録を残さない。
(function(){const re=/[?&]cm_preview=[0-9a-fA-F-]{36}(?:&|#|$)/;let on=false;try{on=re.test(window.parent.location.search)}catch(e){}try{on=on||re.test(document.referrer||'')}catch(e){}
 window.CM_PREVIEW=on;if(!on)return;
 function mem(){const m=new Map();return{get length(){return m.size},key(i){return Array.from(m.keys())[i]??null},getItem(k){k=String(k);return m.has(k)?m.get(k):null},setItem(k,v){m.set(String(k),String(v))},removeItem(k){m.delete(String(k))},clear(){m.clear()}}}
 const ls=mem(),ss=mem();
 try{Object.defineProperty(window,'localStorage',{value:ls,configurable:true});Object.defineProperty(window,'sessionStorage',{value:ss,configurable:true});Object.defineProperty(window,'indexedDB',{value:undefined,configurable:true})}catch(e){}
 window.CM_PREVIEW_SAFE=window.localStorage===ls;
})();
</script>"""

ENGLISH_PREVIEW_JS = r"""<style>.cm-preview-banner{position:sticky;top:0;z-index:1300;background:#fff1c9;color:#6b4b00;border-bottom:1px solid #e2c56d;padding:6px 12px;font-size:14px;font-weight:700;text-align:center}.cm-preview-banner rt,.cm-preview-end rt{font-size:.55em}.cm-preview #connection,.cm-preview .cm-difficult-bar,.cm-preview .cm-save-panel,.cm-preview [data-cm-review]{display:none!important}.cm-preview-end{text-align:center;padding:24px 8px}.cm-preview-end h2{line-height:2.1}.cm-preview-end p{font-size:20px}</style>
<script>
(function(){
 if(!window.CM_PREVIEW)return;
 document.documentElement.classList.add('cm-preview');
 let pargs=null,startedFor=null,pqBusy=false,pqDone=null;
 const ruby=s=>String(s).replace(/\{([^|{}]+)\|([^{}]+)\}/g,'<ruby>$1<rt>$2</rt></ruby>');
 const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const banner=document.createElement('div');banner.className='cm-preview-banner';banner.setAttribute('role','status');
 banner.innerHTML=ruby('{確認|かくにん}モード：この{問題|もんだい}は{記録|きろく}されません');document.body.prepend(banner);
 // 記録の送信・端末の保存・進み具合の鍵を使わない。
 scheduleSync=function(){};
 const baseSelect=selectItems;
 selectItems=function(menu){
  if(!pargs||!qmap[pargs.question_id])return baseSelect(menu);
  if(menu.learning_stage==='matching'&&menu.presentation_mode!=='single_matching10'){
   const other=baseSelect(menu).find(id=>id!==pargs.question_id);return other?[pargs.question_id,other]:[pargs.question_id]}
  return [pargs.question_id]};
 isUnlocked=function(menu){return !!menu&&menu.is_active!==false};
 cmGraduatedUnits=new Set();
 function outcome(){const round=state.history[0];if(!round)return '';const r=(round.responses||[]).find(x=>x.question_id===pargs?.question_id)||(round.responses||[])[0];
  const q=r&&qmap[r.question_id];if(!q||q.correct_option_id==null)return '';return r.selected===q.correct_option_id?'{正解|せいかい}！':'{残念|ざんねん}…'}
 function panel(text,retry){root.innerHTML='<section class="cm-preview-end"><h2>'+ruby(text)+'</h2>'+(retry?'<button type="button" class="primary" id="cmPreviewRetry">'+ruby('もう{一度|いちど} この{問題|もんだい}')+'</button>':'')+'</section>';
  const b=document.getElementById('cmPreviewRetry');if(b)b.onclick=()=>{startedFor=null;state.current=null;go()}}
 const baseRender=render;
 render=function(){
  if(state.view==='question'&&state.current)return baseRender.apply(this,arguments);
  if(!window.CM_PREVIEW_SAFE)return panel('この{画面|がめん}では{確認|かくにん}モードを{使|つか}えません。',false);
  if(!pargs)return panel('{問題|もんだい}を{読|よ}み{込|こ}んでいます…',false);
  if(!pargs.found)return panel('この{問題|もんだい}は{見|み}つかりませんでした。',false);
  if(startedFor){const o=outcome();panel((o?o+'<br>':'')+'{確認|かくにん}が{終|お}わりました（{記録|きろく}はされていません）。',true);
   // 親への質問：問題に答え終わっていたら金メダル（質・説）。途中でやめたときは出さない。
   if(window.cmParentQuestion&&pargs&&((state.history[0]||{}).responses||[]).length)cmParentQuestion.after(pargs.id);return}
  return panel('{問題|もんだい}を{準備|じゅんび}しています…',false)};
 function go(){
  if(!window.CM_PREVIEW_SAFE||!pargs||!pargs.found||!identityReady||startedFor===pargs.id)return;
  // 親への質問：問題を出す前に「どこが難しかった？／何を知りたい？」を声で聞く（終わったら go() にもどる）。
  if(window.cmParentQuestion&&pqDone!==pargs.id&&qmap[pargs.question_id]){if(!pqBusy){pqBusy=true;const id=pargs.id;cmParentQuestion.before(id,()=>{pqBusy=false;pqDone=id;go()},{mount:c=>banner.after(c)})}return}
  const q=qmap[pargs.question_id],m=q&&(mmap[pargs.menu_id]||menus.find(x=>x.category_id===q.category_id&&x.difficulty_id===q.difficulty_id));
  startedFor=pargs.id;
  if(!q||!m){pargs={...pargs,found:false};render();return}
  state.current=null;openLesson(m.menu_id);
  if(state.view!=='question'){pargs={...pargs,found:false};startedFor=null;render()}
 }
 window.addEventListener('message',e=>{if(e.source!==parent||e.data?.type!=='streamlit:render')return;
  const p=e.data.args?.preview_question;if(!p)return;if(!pargs||pargs.id!==p.id)pargs=p;
  setTimeout(()=>{if(startedFor!==pargs.id){if(pargs.found)go();else render()}},0);
 });
})();
</script>"""


def _english_preview_frontend(frontend):
    """みまもりの「むずかしい」一覧から開いた1問を、記録せずに解ける確認モード。"""
    head = '<head><meta charset="UTF-8">'
    assert frontend.count(head) == 1
    frontend = frontend.replace(head, head + CM_PREVIEW_HEAD_JS + CM_PARENT_QUESTION_JS, 1)
    end = frontend.rindex('</body>')
    return frontend[:end] + ENGLISH_PREVIEW_JS + frontend[end:]


LISTENING_GATE_PATCHES=[
 # きいて えらぶ は、4たくを ぜんぶ 金メダルに してから ひらく（いちばん上のコース）。
 ("\n return menu.learning_stage==='matching'||menu.learning_stage==='listening';\n}",
  "\n if(menu.learning_stage==='listening')return (menu.unlock_requirements?.all_best_grade_gold||[]).every(id=>bestGradeFor(id)==='gold');\n return menu.learning_stage==='matching';\n}"),
 ("const status=locked?(!foundationGold()?'ABCと たんごの 金メダルで ひらく':",
  "const status=locked?(!foundationGold()?'ABCと たんごの 金メダルで ひらく':m.learning_stage==='listening'?'4たくを ぜんぶ 金メダルに すると ひらく':"),
]


def _english_listening_gate_frontend(frontend):
    for before, after in LISTENING_GATE_PATCHES:
        assert frontend.count(before) == 1, before
        frontend = frontend.replace(before, after, 1)
    return frontend



# 出題の優先（2026-12-17、ちょこまな共通）：
# ①やったことない問題と前回まちがえた問題（いちばん新しい最初の答えが不正解）を先に（その中はランダム）。
# ②次に、正解したことはあるが正解率が低い問題（80%未満）を正解率の低い順に。③その次に、しばらく出ていない問題（最後に出た日が古い順）。
# 正解・不正解のない「見て聞く」問題は②がなく、①のあとは③。決まった組を順に見る「マッチング」の出し方は変えない。
ENGLISH_PRIORITY_PATCHES = [
    (" const used=new Map();for(const h of state.history){for(const r of h.responses||[]){used.set(r.question_id,(used.get(r.question_id)||0)+1)}}\n const salt=rand(5);\n return pool.slice().sort((a,b)=>(used.get(a.question_id)||0)-(used.get(b.question_id)||0)||hashNum(a.question_id+salt)-hashNum(b.question_id+salt))",
     " const st=new Map();for(const h of state.history){const at=Date.parse(h.started_at||'')||0;for(const r of h.responses||[]){const x=st.get(r.question_id)||{n:0,c:0,graded:0,last:null,at:0};x.n++;x.at=Math.max(x.at,at);const hq=qmap[r.question_id];if(hq&&hq.correct_option_id!=null&&r.selected!=='speech_unverified'){const ok=r.selected===hq.correct_option_id;x.graded++;if(ok)x.c++;x.last=ok}st.set(r.question_id,x)}}\n const salt=rand(5),cmKey=q=>{const x=st.get(q.question_id);if(!x||x.last===false)return [0,hashNum(q.question_id+salt)];if(x.graded&&x.c/x.graded<0.8)return [1,x.c/x.graded];return [2,x.at]};\n return pool.slice().sort((a,b)=>{const x=cmKey(a),y=cmKey(b);return x[0]-y[0]||x[1]-y[1]||hashNum(a.question_id+salt)-hashNum(b.question_id+salt)})"),
]

ENGLISH_VARIED_OPTIONS_JS = (
 "function cmShapeKey(o){return Object.keys(o).filter(k=>k!=='id').sort().join(',')}"
 "function cmShuffle(a){const r=a.slice();for(let i=r.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[r[i],r[j]]=[r[j],r[i]]}return r}"
 "function cmVaried(s,q){if(!s||!q||!Array.isArray(q.options)||q.options.length<3||q.assessment_method!=='automatic'||!/^quiz/.test(q.category_id||''))return q;"
 "s.cmOpts=s.cmOpts||{};const shape=cmShapeKey(q.options[0]),pool={};"
 "for(const x of questions){if(x.question_family_id!==q.question_family_id)continue;for(const o of x.options||[])if(cmShapeKey(o)===shape&&!pool[o.id])pool[o.id]=o}"
 "let ids=s.cmOpts[q.question_id];if(!Array.isArray(ids)||!ids.every(id=>pool[id])||!ids.includes(q.correct_option_id)){"
 "const others=cmShuffle(Object.keys(pool).filter(id=>id!==q.correct_option_id)).slice(0,q.options.length-1);"
 "ids=cmShuffle([q.correct_option_id,...others]);if(ids.length!==q.options.length)ids=cmShuffle(q.options.map(o=>o.id));s.cmOpts[q.question_id]=ids}"
 "return {...q,options:ids.map(id=>pool[id]||q.options.find(o=>o.id===id))}}"
)

def _english_varied_options_frontend(frontend):
    """4たくの問題は、出すたびにまちがいの選択肢を同じグループから選び直し、答えの位置もランダムにする。
    選んだ並びはそのチャレンジの中では保存し（state.current.cmOpts）、開き直しても同じ並びで出す。"""
    before = "function currentQuestion(s=state.current){return s&&qmap[s.items[s.position]]}"
    assert frontend.count(before) == 1
    return frontend.replace(before, ENGLISH_VARIED_OPTIONS_JS +
        "function currentQuestion(s=state.current){return s&&cmVaried(s,qmap[s.items[s.position]])}", 1)

def _english_priority_frontend(frontend):
    for before, after in ENGLISH_PRIORITY_PATCHES:
        assert frontend.count(before) == 1, before[:80]
        frontend = frontend.replace(before, after, 1)
    return frontend

def _cm_publish_page(frontend, folder, static_args=None):
    """画面を folder に書き出す。変わらない大きな部分は別ファイルにして、ブラウザに覚えさせる（2026-12-22）。

    index.html は Streamlit がキャッシュさせないので、中のプログラムは中身から名前を付けた .js に分ける。
    static_args（教材など、いつも同じ引数）は、再描画のたびに送り直さず、画面側で受け取った引数に足す。
    辞書どうしで名前が重なる引数は、毎回送る中身のほうを優先して1段だけ合わせる。
    """
    import os
    folder = Path(folder)
    retry = ("onerror=\"try{const k='cm_asset_retry',t=Date.now();if(t-(+sessionStorage.getItem(k)||0)>20000)"
             "{sessionStorage.setItem(k,t);location.reload()}}catch(e){}\"")

    def script(name, content):
        raw = content.encode('utf-8')
        target = folder / f"{name}-{hashlib.sha256(raw).hexdigest()[:16]}.js"
        if not target.exists() or target.stat().st_size != len(raw):
            part = target.with_name(target.name + '.' + os.urandom(4).hex())
            part.write_bytes(raw)
            part.replace(target)
        return f'<script charset="utf-8" src="{target.name}" {retry}></script>'

    parts, position, first = [], 0, None
    while (start := frontend.find('<script', position)) >= 0:
        opened = frontend.index('>', start) + 1
        closed = frontend.index('</script>', opened)
        if first is None:
            first = len(parts) + 1
        parts.append(frontend[position:start])
        body = frontend[opened:closed]
        end = closed + len('</script>')
        plain = frontend[start:opened] == '<script>' and len(body) > 50000
        parts.append(script('app', body) if plain else frontend[start:end])
        position = end
    parts.append(frontend[position:])
    if static_args:
        text = json.dumps(static_args, ensure_ascii=False, separators=(',', ':'))
        for before, after in (('\\', '\\\\'), ("'", "\\'"), ('\u2028', '\\u2028'), ('\u2029', '\\u2029')):
            text = text.replace(before, after)
        # いちばん先に登録するので、画面のプログラムが受け取る前に足し終わる。毎回新しい写しを渡す。
        parts.insert(first, script('static', "(()=>{const text='" + text + """';
addEventListener('message',event=>{
 if(event.source!==parent||event.data?.type!=='streamlit:render'||!event.data.args)return;
 const args=event.data.args,fixed=JSON.parse(text),plain=v=>v&&typeof v==='object'&&!Array.isArray(v);
 for(const key in fixed)args[key]=plain(fixed[key])&&plain(args[key])?{...fixed[key],...args[key]}:fixed[key];
});
})();"""))
    part = folder / ('index.html.' + os.urandom(4).hex())
    part.write_text(''.join(parts), encoding='utf-8')
    part.replace(folder / 'index.html')


# いつも同じ引数（単元と問題。約370KB）。画面側に1回だけ渡し、再描画のたびには送らない。
def _cm_static_args():
    return dict(menus=MENUS, questions=QUESTIONS, version=CONTENT_VERSION)


def _stamp_dismiss_frontend(frontend):
    """みまもりから届いた応援スタンプ：押したら消す（この端末で覚える）。「全体」あては送ってから1日で自動的に消す。

    受け取り（メダル・メッセージ）は本体の通知で行うので、ここで消しても受け取りには影響しない。
    """
    patches = [
        (" function stampStrip(){",
         """ const STAMP_GONE_KEY='cm_stamp_dismissed_v1',STAMP_GENERAL_MS=86400000,stampGoneNow=new Set();
 function stampGoneIds(){try{const v=JSON.parse(localStorage.getItem(STAMP_GONE_KEY));return Array.isArray(v)?v:[]}catch{return []}}
 function stampGone(r){return stampGoneNow.has(r.id)||stampGoneIds().includes(r.id)||(r.target_type==='general'&&Date.now()-Date.parse(r.created_at)>STAMP_GENERAL_MS)}
 function stampDismiss(id){stampGoneNow.add(id);try{localStorage.setItem(STAMP_GONE_KEY,JSON.stringify([...stampGoneIds().filter(x=>x!==id),id].slice(-200)))}catch{}}
 function stampStrip(){"""),
        ("const applicable=rows.filter(r=>r.target_type==='general'||", "const applicable=rows.filter(r=>!stampGone(r)).filter(r=>r.target_type==='general'||"),
        ("if(!applicable.length){old?.remove();return}", "if(!applicable.length){if(old){old.remove();a.resize?.()}return}"),
        ("b.setAttribute('aria-label',d.label+'・送信者を確認')", "b.setAttribute('aria-label',d.label+'・送信者を確認して消す')"),
        ("b.onclick=()=>cmShowSupporter(actor.name);", "b.onclick=()=>{stampDismiss(r.id);stampStrip();cmShowSupporter(actor.name)};"),
    ]
    for before, after in patches:
        assert frontend.count(before) == 1, before
        frontend = frontend.replace(before, after, 1)
    return frontend


import streamlit as st

# ── 読み上げの音声（2026-12-24、ちょこまな共通） ──────────────────────────────
# 端末の合成音声はアプリからイントネーションを指定できず、読みや高低がくずれることがある。
# そこで、読み上げをクラウドの日本語音声（Azure AI Speech。Supabase の Edge Function「chokomana-tts」経由）で行う。
# ・画面側は speechSynthesis.speak / cancel を包むだけなので、各画面の読み上げ処理（カラオケ表示・速度・聞き終わりの判定）はそのまま動く。
# ・一度作った音声は Supabase に保存して使い回す（同じ文は2回目から通信1回・Azure の文字数は増えない）。
# ・音声が取れないとき（未設定・通信失敗）は、これまでどおり端末の音声で読む。
# ・無料枠を使い切ったときは新しい音声を作りに行かず、保存済みの文だけクラウド音声、新しい文は端末の音声で読む（来月に自動で戻る）。
# ・Azure のキーは Supabase 側だけに置く。ここで画面に渡すのは、日替わりの合言葉（キーそのものではない）だけ。
CM_CLOUD_TTS_JS = r"""/* ちょこまな共通：読み上げをクラウドの日本語音声（Azure、Supabase の chokomana-tts 経由）に切り替える。
   既存の speechSynthesis.speak / cancel をそのまま包むので、各アプリの読み上げ処理は変えない。
   音声が取れないとき（未設定・通信失敗）は、これまでどおり端末の音声で読む。
   無料枠を使い切ったとき（limited）は新しい音声を作りに行かず、保存済みの文だけクラウド音声、新しい文は端末の音声で読む。 v2 */
(()=>{
 if(window.cmCloudTts)return;
 const api=window.cmCloudTts={active:false,maxWait:2200,prefetch(){},configure(){}};
 const synth=window.speechSynthesis;
 if(!synth||typeof SpeechSynthesisUtterance==='undefined'||typeof fetch!=='function'||typeof Audio==='undefined')return;
 const proto=Object.getPrototypeOf(synth);
 const native={speak:synth.speak.bind(synth),cancel:synth.cancel.bind(synth),pause:synth.pause.bind(synth),resume:synth.resume.bind(synth)};
 const nativeFlag=name=>{try{return !!Object.getOwnPropertyDescriptor(proto,name).get.call(synth)}catch(e){return false}};
 let cfg=null,info=null,pingAt=0,pinging=null,failures=0,retryAt=0,postAt=0;
 let queue=[],current=null,serial=0,audio=null;
 const clips=new Map();
 const clean=t=>String(t??'').normalize('NFC').replace(/[\u0000-\u001f\u007f]/g,' ').replace(/\s+/g,' ').trim();
 const usable=t=>!!t&&!!info&&t.length<=(info.max||600)&&/[\p{L}\p{N}]/u.test(t);
 const japanese=u=>u.lang?/^ja/i.test(u.lang):/[\u3040-\u30ff\u4e00-\u9fff]/.test(u.text||'');
 const clamp=(v,lo,hi)=>Math.min(hi,Math.max(lo,Number.isFinite(+v)?+v:1));
 function setActive(){api.active=!!(cfg&&info&&info.enabled&&Date.now()>=retryAt)}
 function ping(force){
  if(!cfg||pinging)return pinging;
  if(!force&&info&&Date.now()-pingAt<(info.enabled?(info.limited?600000:1800000):120000))return null;
  pingAt=Date.now();
  pinging=fetch(cfg.url,{cache:'no-store'}).then(r=>r.ok?r.json():null).then(j=>{if(j&&typeof j.enabled==='boolean'){info=j;setActive()}}).catch(()=>{}).finally(()=>{pinging=null});
  return pinging;
 }
 api.configure=c=>{
  if(!c||typeof c.url!=='string'||typeof c.token!=='string'||!/^(https:\/\/|http:\/\/(127\.0\.0\.1|localhost)[:\/])/.test(c.url))return;
  const changed=!cfg||cfg.url!==c.url;
  cfg={url:c.url,token:c.token};
  if(changed)info=null;
  setActive();ping(changed);
 };
 addEventListener('message',e=>{const d=e.data;if(d&&d.type==='streamlit:render'&&d.args&&d.args.cm_tts)api.configure(d.args.cm_tts)});
 function trouble(status){
  if(status===503){if(info)info.enabled=false;pingAt=Date.now()}
  else if(status===401)retryAt=Date.now()+600000;
  else if(++failures>=3){failures=0;retryAt=Date.now()+120000}
  setActive();
  if(retryAt>Date.now())setTimeout(setActive,retryAt-Date.now()+50);
 }
 async function sha256(text){
  if(!(window.crypto&&crypto.subtle))return null;
  const b=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text));
  return [...new Uint8Array(b)].map(x=>x.toString(16).padStart(2,'0')).join('');
 }
 async function download(text){
  try{
   const hash=await sha256(info.voice+'\n'+text).catch(()=>null);
   if(hash&&info.base){
    const r=await fetch(info.base+hash+'.mp3').catch(()=>null);
    if(r&&r.ok){const b=await r.blob();if(b.size>200){failures=0;return URL.createObjectURL(b)}}
   }
   // 無料枠を使い切っている間・混み合っている間は、新しい音声を作りに行かない（待たせずに端末の音声で読む）。
   if(info.limited||Date.now()<postAt)return null;
   const r=await fetch(cfg.url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text,token:cfg.token})});
   if(r.status===429){
    const j=await r.json().catch(()=>null);
    if(j&&j.error==='busy')postAt=Date.now()+Math.min(300,Math.max(10,+j.retry||30))*1000;
    else{info.limited=true;pingAt=Date.now()}
    return null;
   }
   if(!r.ok){trouble(r.status);return null}
   const b=await r.blob();
   if(b.size<=200){trouble(0);return null}
   failures=0;return URL.createObjectURL(b);
  }catch(e){trouble(0);return null}
 }
 function load(raw){
  const text=clean(raw);
  if(!api.active||!usable(text))return Promise.resolve(null);
  let p=clips.get(text);
  if(p){clips.delete(text);clips.set(text,p);return p}
  p=download(text).then(url=>{if(!url)clips.delete(text);return url});
  clips.set(text,p);
  if(clips.size>80){const [old,op]=clips.entries().next().value;clips.delete(old);op.then(u=>{if(u&&!(current&&current.url===u))URL.revokeObjectURL(u)})}
  return p;
 }
 api.prefetch=list=>{
  if(!api.active)return;
  (Array.isArray(list)?list:[list]).slice(0,8).forEach(t=>{load(t)});
 };
 function fire(u,type,init){
  let ev=null;
  const base={utterance:u,charIndex:0,charLength:0,elapsedTime:0,name:''};
  try{ev=type==='error'?new SpeechSynthesisErrorEvent('error',{...base,...init}):new SpeechSynthesisEvent(type,{...base,...init})}
  catch(e){
   ev=new Event(type);
   for(const [k,v] of Object.entries({...base,...init}))try{Object.defineProperty(ev,k,{value:v})}catch(x){}
  }
  try{u.dispatchEvent(ev)}catch(e){}
 }
 function stopAudio(){
  if(!audio)return;
  audio.onplaying=audio.onended=audio.onerror=null;
  try{audio.pause()}catch(e){}
  audio.removeAttribute('src');
 }
 function finish(c){
  clearInterval(c.timer);
  if(current===c)current=null;
  pump();
 }
 function useNative(c){
  if(current!==c)return;
  c.native=true;
  let guard=null;
  const done=()=>{clearTimeout(guard);c.u.removeEventListener('end',done);c.u.removeEventListener('error',done);finish(c)};
  c.u.addEventListener('end',done);c.u.addEventListener('error',done);
  guard=setTimeout(done,4000+String(c.u.text||'').length*450);
  try{native.speak(c.u)}catch(e){done()}
 }
 function play(c,url){
  const u=c.u,text=String(u.text||''),a=audio??=new Audio();
  stopAudio();
  c.url=url;
  const rate=clamp(u.rate,.5,3);
  a.preload='auto';a.src=url;
  try{a.preservesPitch=true}catch(e){}
  a.defaultPlaybackRate=rate;a.playbackRate=rate;
  try{a.volume=clamp(u.volume,0,1)}catch(e){}
  let last=-1;
  a.onplaying=()=>{
   if(current!==c||c.started)return;
   c.started=true;c.at=performance.now();
   a.playbackRate=rate;
   fire(u,'start');
   c.timer=setInterval(()=>{
    if(current!==c||!(a.duration>0)||!Number.isFinite(a.duration))return;
    const i=Math.min(text.length-1,Math.floor(text.length*a.currentTime/a.duration));
    if(i>last){last=i;fire(u,'boundary',{charIndex:i,charLength:1,name:'word',elapsedTime:(performance.now()-c.at)/1000})}
   },90);
  };
  a.onended=()=>{
   if(current!==c)return;
   stopAudio();
   fire(u,'end',{charIndex:text.length,elapsedTime:(performance.now()-(c.at||performance.now()))/1000});
   finish(c);
  };
  a.onerror=()=>{
   if(current!==c)return;
   stopAudio();
   if(!c.started){useNative(c);return}
   fire(u,'error',{error:'synthesis-failed'});finish(c);
  };
  try{
   const p=a.play();
   if(p&&p.catch)p.catch(()=>{if(current===c&&!c.started){stopAudio();useNative(c)}});
  }catch(e){stopAudio();useNative(c)}
 }
 function pump(){
  if(current||!queue.length)return;
  const c=current={u:queue.shift(),id:++serial,started:false,native:false,paused:false,timer:null,url:null};
  if(!api.active){useNative(c);return}
  let decided=false;
  const wait=setTimeout(()=>{if(!decided&&current===c){decided=true;useNative(c)}},api.maxWait);
  load(c.u.text).then(url=>{
   if(decided||current!==c)return;
   decided=true;clearTimeout(wait);
   if(url)play(c,url);else useNative(c);
  });
 }
 synth.speak=function(u){
  if(cfg)ping(false);
  if(!(u instanceof SpeechSynthesisUtterance)||!japanese(u)||(!api.active&&!current&&!queue.length))return native.speak(u);
  queue.push(u);
  if(api.active)load(u.text);
  pump();
 };
 synth.cancel=function(){
  const c=current,waiting=queue;
  queue=[];current=null;serial++;
  if(c&&!c.native){
   clearInterval(c.timer);stopAudio();
   setTimeout(()=>fire(c.u,'error',{error:c.started?'interrupted':'canceled'}),0);
  }
  waiting.forEach(u=>setTimeout(()=>fire(u,'error',{error:'canceled'}),0));
  return native.cancel();
 };
 synth.pause=function(){
  if(current&&!current.native&&current.started&&audio&&!audio.paused){current.paused=true;try{audio.pause()}catch(e){}}
  return native.pause();
 };
 synth.resume=function(){
  if(current&&!current.native&&current.paused&&audio){current.paused=false;const p=audio.play();if(p&&p.catch)p.catch(()=>{})}
  return native.resume();
 };
 try{
  Object.defineProperty(synth,'speaking',{configurable:true,get:()=>!!current||nativeFlag('speaking')});
  Object.defineProperty(synth,'pending',{configurable:true,get:()=>queue.length>0||nativeFlag('pending')});
  Object.defineProperty(synth,'paused',{configurable:true,get:()=>!!(current&&current.paused)||nativeFlag('paused')});
 }catch(e){}
})();"""

_CM_TTS_FAILED_AT = [0.0]

@st.cache_data(ttl=3600, show_spinner=False)
def _cm_tts_shared_secret(url, _key):
    import json as _json, urllib.request as _request
    headers = {'apikey': _key, 'Accept': 'application/json'}
    if _key.startswith('eyJ'):
        headers['Authorization'] = 'Bearer ' + _key
    request = _request.Request(url + '/rest/v1/chokomana_tts_config?select=secret&limit=1', headers=headers)
    with _request.urlopen(request, timeout=6) as response:
        rows = _json.loads(response.read().decode('utf-8'))
    return str(rows[0]['secret'])

def cm_tts_config(url, key):
    import hmac as _hmac, hashlib as _hashlib, time as _time
    from datetime import datetime as _dt, timezone as _tz
    url = str(url or '').strip().rstrip('/'); key = str(key or '').strip()
    if not url or not key or _time.time() - _CM_TTS_FAILED_AT[0] < 300:
        return None
    try:
        shared = _cm_tts_shared_secret(url, key)
    except Exception:
        _CM_TTS_FAILED_AT[0] = _time.time()
        return None
    day = _dt.now(_tz.utc).strftime('%Y-%m-%d')
    return {'url': url + '/functions/v1/chokomana-tts',
            'token': _hmac.new(shared.encode(), ('cm-tts:' + day).encode(), _hashlib.sha256).hexdigest()}


def _cm_cloud_tts_frontend(frontend, config=None):
    # 画面のどのプログラムよりも先に読み込む（最初の <script> の前に入れる）。
    # config を渡したときは、その場で接続先を教える（部品の引数で受け取れない画面用）。
    extra = ''
    if config:
        import json as _json
        extra = '<script>window.cmCloudTts&&cmCloudTts.configure(' + _json.dumps(config) + ')</script>\n'
    cut = frontend.index('<script>')
    return frontend[:cut] + '<script>' + CM_CLOUD_TTS_JS + '</script>\n' + extra + frontend[cut:]


def component(packed_html, catalog_stamp=''):
    frontend = __import__('zlib').decompress(__import__('base64').b64decode(packed_html)).decode('utf-8')
    frontend = _cm_parent_question_frontend(frontend)
    frontend = _mic_raw_frontend(frontend)
    frontend = _english_listening_gate_frontend(frontend)
    frontend = _english_preview_frontend(frontend)
    frontend = _english_priority_frontend(frontend)
    frontend = _english_varied_options_frontend(frontend)
    frontend = _stamp_dismiss_frontend(frontend)
    frontend = _cm_cloud_tts_frontend(frontend)
    import streamlit.components.v1 as components
    static_args = _cm_static_args()
    digest = hashlib.sha256(('split-v1' + json.dumps(static_args, ensure_ascii=False) + frontend).encode()).hexdigest()[:12]
    root=Path(tempfile.gettempdir())/('cm_english_'+digest);root.mkdir(exist_ok=True,parents=True)
    target=root/'index.html'
    if not target.exists():_cm_publish_page(frontend,root,static_args)
    return components.declare_component('cm_english_'+digest,path=str(root))

# Single-file frontend embedded after build. No external frontend.html dependency.
from base64 import b64decode as _frontend_b64decode
from zlib import decompress as _frontend_decompress
_FRONTEND_B64 = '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'
PACKED_HTML = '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'

def cm_capture_plan_ticket(state, ticket):
    if isinstance(ticket,str) and 20 <= len(ticket) <= 256:
        digest = hashlib.sha256(ticket.encode()).hexdigest()
        if state.get('_cm_plan_fingerprint') != digest:
            state['_cm_plan_fingerprint'] = digest
            state['_cm_plan_ticket'] = ticket
            state.pop('_cm_plan_assignment',None)


def cm_verified_plan_assignment(state, profile, source, rows_reader):
    import uuid,datetime
    if not profile:
        return None
    cached = state.get('_cm_plan_assignment')
    if cached and cached.get('_profile') == str(profile):
        return {k:v for k,v in cached.items() if k!='_profile'}
    ticket = state.get('_cm_plan_ticket')
    if not ticket:
        return None
    params={'ticket_hash':'eq.'+hashlib.sha256(ticket.encode()).hexdigest(),
        'profile_id':'eq.'+str(profile),'source_app':'eq.'+source,
        'expires_at':'gt.'+datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'select':'plan_item_id,menu_id,content_version,launch_mode,used_at','limit':'1'}
    try:
        rows = rows_reader(params)
    except Exception:
        return None
    if not isinstance(rows,list) or len(rows)!=1 or not rows[0].get('used_at') or not rows[0].get('plan_item_id'):
        return None
    row=rows[0]
    try:
        item=str(uuid.UUID(row['plan_item_id']))
    except (ValueError,TypeError,AttributeError):
        return None
    menu=row.get('menu_id'); version=row.get('content_version')
    if not isinstance(menu,str) or not menu.startswith(source+(':' if source=='soroban' else '.')) or len(menu)>160:
        return None
    if not isinstance(version,str) or len(version)>160:
        return None
    mode=row.get('launch_mode')
    if mode not in ('learn','challenge','review','reading_aloud'):
        return None
    out={'plan_item_id':item,'menu_id':menu,'content_version':version,'mode':mode,
         'nonce':state['_cm_plan_fingerprint'],'_profile':str(profile)}
    state['_cm_plan_assignment']=out
    state.pop('_cm_plan_ticket',None)
    return {k:v for k,v in out.items() if k!='_profile'}

def cm_graduation_snapshot(rows, profile, source):
    if not isinstance(rows, list) or len(rows) > 1:
        raise ValueError('invalid graduation state')
    if not rows:
        return {}
    row = rows[0]
    if str(row.get('profile_id')) != str(profile) or row.get('source_app') != source:
        raise ValueError('graduation owner mismatch')
    items = row.get('items')
    if not isinstance(items, dict):
        raise ValueError('invalid graduation items')
    return {key: item for key, item in items.items()
            if key.startswith(('unit:', 'question:')) and isinstance(item, dict)}


def cm_poll_graduation(st, state, profile, source, read_rows):
    # The profile comes from the server-verified link, never the browser message.
    if state.get('_cm_graduation_owner') != profile:
        state['_cm_graduation_owner'] = profile
        state['_cm_graduation_units'] = []
        state.pop('_cm_graduation_checked', None)
    if not profile:
        return
    import time
    if time.monotonic() - state.get('_cm_graduation_checked', -15) < 14:
        return
    state['_cm_graduation_checked'] = time.monotonic()
    try:
        items = cm_graduation_snapshot(read_rows(), profile, source)
    except Exception as exc:
        import logging
        logging.getLogger('chokomana_graduation').warning('%s graduation read failed (%s)', source, type(exc).__name__)
        return
    units = sorted(key[5:] for key, item in items.items()
                   if key.startswith('unit:') and isinstance(item.get('record'), dict))
    if units != state['_cm_graduation_units']:
        state['_cm_graduation_units'] = units
        st.rerun()


def cm_preview_row(st, client):
    """みまもりの「むずかしい」一覧から ?cm_preview=<その記録のID> で開かれたときの問題。"""
    import re
    raw = str(st.query_params.get('cm_preview') or '').strip().lower()
    if not re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', raw):
        return None
    cached = st.session_state.get('cm_preview_row')
    if isinstance(cached, dict) and cached.get('id') == raw:
        return cached
    row = {'id': raw, 'found': False}
    if client is None:
        return row
    try:
        data = (client.table('cm_watch_difficulties').select('question_id,menu_id,snapshot')
                .eq('id', raw).eq('source_app', 'english').limit(1).execute().data)
    except Exception:
        return row
    if data:
        row.update(data[0], found=True)
    st.session_state['cm_preview_row'] = row
    return row


def main():
 import streamlit as st
 st.set_page_config(page_title='ちょこまな（英語）',page_icon='🔤',layout='wide',initial_sidebar_state='collapsed')
 st.markdown('<style>.stApp{background:#f7f5ef}.block-container{padding:.3rem!important;max-width:1180px!important}header[data-testid="stHeader"]{display:none}</style>',unsafe_allow_html=True)
 def secret(k):
  try:return str(st.secrets.get(k,'')).strip()
  except Exception:return ''
 url=secret('SUPABASE_URL');key=secret('SUPABASE_SERVICE_ROLE_KEY') or secret('SUPABASE_SECRET_KEY')
 hub=secret('CHOKOMANA_HUB_URL') or 'https://chokomana-hkgx4uyxxezjtr2sj35jwj.streamlit.app/'
 app_url=secret('ENGLISH_APP_URL') or 'https://chokomanaeigojunior-wuyqysc66uknyiyvpdvaw2.streamlit.app/'
 client=None;err=None
 if url and key:
  try:client=server_client(url,key) if https(url) else None
  except Exception:err='Supabaseに接続できません。端末内で学習できます。'
 preview=cm_preview_row(st,client)
 if preview:
  # 確認モード：学習者の確認・履歴・記録を行わず、1問だけ解く。画面からの保存の依頼はすべて受け付けない。
  snap=preview.get('snapshot') if isinstance(preview.get('snapshot'),dict) else {}
  q=snap.get('question') if isinstance(snap.get('question'),dict) else {}
  qid=str(q.get('question_id') or preview.get('question_id') or '')
  args=dict(hub_url=hub if https(hub) else '',identity_ready=False,linked=False,graduated_units=[],
            preview_question={'id':preview['id'],'found':bool(preview.get('found')) and any(x.get('question_id')==qid for x in QUESTIONS),'question_id':qid,'menu_id':str(preview.get('menu_id') or '')})
  ctx=st.session_state.get('identity')
  if ctx:args.update(ctx,identity_ready=True)
  event=st.cache_resource(show_spinner=False)(component)(PACKED_HTML,CONTENT_VERSION)(**args,cm_tts=cm_tts_config(url,key),hub_speech_speed=None,key='cm_english_board_preview',default=None)
  if isinstance(event,dict) and event.get('action')=='hello' and event.get('hello_id')!=st.session_state.get('last_hello'):
   st.session_state['last_hello']=event.get('hello_id')
   st.session_state['identity']=dict(profile_id='preview:'+preview['id'][:8],linked=False,history=[],identity_reply_id=event.get('hello_id'),connection_code='preview',link_message='確認モード（記録されません）')
   st.rerun()
  return
 ticket=st.query_params.get('cm_launch')
 cm_capture_plan_ticket(st.session_state,ticket)
 if ticket:
  fingerprint=hashlib.sha256(ticket.encode()).hexdigest()
  if fingerprint!=st.session_state.get('launch_instance'):
   for name in ('identity','last_hello','last_seq','ack','device'):
    st.session_state.pop(name,None)
   st.session_state['launch_instance']=fingerprint
   st.session_state['pending_launch']=ticket
 ctx=st.session_state.get('identity')
 args=dict(hub_url=hub if https(hub) else '',identity_ready=bool(ctx),linked=False)
 if ctx:
  args.update(ctx)
  if ctx.get('linked') and client:
   def plan_rows(p):
    q=client.table('chokomana_launch_tickets').select(p['select'])
    for k in ('ticket_hash','profile_id','source_app'):q=q.eq(k,p[k][3:])
    return q.gt('expires_at',p['expires_at'][3:]).limit(1).execute().data
   args['plan_launch']=cm_verified_plan_assignment(st.session_state,ctx['profile_id'],'english',plan_rows)
 profile = ctx['profile_id'] if ctx and ctx.get('linked') and client else None
 @st.fragment(run_every=15)
 def check_graduation():
  cm_poll_graduation(st, st.session_state, profile, 'english', lambda: (client.table('chokomana_graduation_states').select('profile_id,source_app,items')
            .eq('profile_id',profile).eq('source_app','english').limit(1).execute().data))
 check_graduation()
 args['graduated_units'] = st.session_state.get('_cm_graduation_units', [])
 if st.session_state.get('ack'):args['ack']=st.session_state['ack']
 event=st.cache_resource(show_spinner=False)(component)(PACKED_HTML,CONTENT_VERSION)(**args,cm_tts=cm_tts_config(url,key),hub_speech_speed=st.query_params.get('cm_speech_speed'),key='cm_english_board_v19_'+st.session_state.get('launch_instance','standalone')[:16],default=None)
 if not isinstance(event,dict):return
 if event.get('action')=='hello':
  if event.get('hello_id')==st.session_state.get('last_hello'):return
  st.session_state['last_hello']=event.get('hello_id');device=event.get('device')
  try:proof=device_hash(device)
  except ValueError:return
  profile='local:'+proof[:32];linked=False;history=[];message=err;connection_code='client_init_failed' if err else 'config_missing'
  if client:
   ticket=st.session_state.get('pending_launch')
   try:
    profile,linked=claim_identity(client,device,ticket)
    connection_code='linked'
    st.session_state.pop('pending_launch',None)
    if 'cm_launch' in st.query_params:del st.query_params['cm_launch']
   except Exception as exc:
    logging.getLogger('chokomana_english').warning('identity stage failed (%s)',type(exc).__name__)
    connection_code='launch_ticket_rejected' if ticket else 'identity_unavailable'
    message='起動リンクが期限切れか、別の端末で使用されています。本体の「更新」を押して、新しいリンクから開いてください。' if ticket else '保存先で学習者を確認できませんでした。「連携を再確認」を押してください。'
    profile='local:'+proof[:32];linked=False
   if linked:
    warnings=[]
    try:history=list_history(client,profile)
    except Exception as exc:
     warnings.append('学習履歴取得（'+type(exc).__name__+'）')
     logging.getLogger('chokomana_english').warning('history stage failed (%s)',type(exc).__name__)
    try:publish_catalog(client,app_url)
    except Exception as exc:
     warnings.append('教材一覧登録（'+type(exc).__name__+'）')
     logging.getLogger('chokomana_english').warning('catalog stage failed (%s)',type(exc).__name__)
    message=('識別は成功しました。確認が必要：'+'・'.join(warnings)) if warnings else None
  st.session_state['device']=device
  st.session_state['identity']=dict(profile_id=profile,linked=linked,history=history,identity_reply_id=event.get('hello_id'),connection_code=connection_code,
   link_message=(message or ('Supabaseに保存できます' if linked else '保存先の接続設定を確認できません。管理者に連絡してください。')))
  st.session_state['ack']=None;st.rerun()
 if event.get('action')=='sync' and ctx:
  seq=event.get('seq')
  if type(seq) is not int or seq<=st.session_state.get('last_seq',0):return
  st.session_state['last_seq']=seq
  ack=dict(seq=seq,profile_id=ctx['profile_id'],success=False)
  if ctx['linked'] and client and event.get('device')==st.session_state.get('device'):
   try:
    result=save_records(client,ctx['profile_id'],event['device'],event.get('events') or [],event.get('summary'))
    ack.update(success=True,**result)
   except Exception as exc:
    # Keep private data out of the UI. The error code is enough for diagnostics.
    code=getattr(exc,'code',None)
    logging.getLogger('chokomana_english').error('DB record save failed: %s (code=%s)',type(exc).__name__,str(code or 'unknown'))
    ack['message']='学習記録をSupabaseへ保存できていません。端末の未送信記録を保持しています。'
    if isinstance(code,str) and code in ('23502','23503','23505','42501','PGRST204'):
     ack['error_code']=code
  else:ack['message']='端末内保存のみ。ちょこまな未連携です。'
  st.session_state['ack']=ack;st.rerun()

if __name__=='__main__':
 if '--catalog-count' in sys.argv:
  print(json.dumps(dict(menus=len(MENUS),questions=len(QUESTIONS),skills=sum(r['entry_type']=='skill' for r in CATALOG_ROWS),content_version=CONTENT_VERSION),ensure_ascii=False))
 else:main()

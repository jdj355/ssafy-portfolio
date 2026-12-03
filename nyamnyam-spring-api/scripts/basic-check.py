"""선택 실행: python scripts/basic-check.py http://localhost:8081
Python 3 표준 라이브러리만 사용. 검증용 회원을 생성/삭제합니다.
"""
import http.cookiejar
import json
import sys
import urllib.error
import urllib.request
import uuid

base = sys.argv[1] if len(sys.argv) > 1 else 'http://localhost:8080'
client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
count = 0

def call(method, path, data=None, status=200):
    global count
    req = urllib.request.Request(base + path, method=method,
        data=json.dumps(data).encode() if data is not None else None,
        headers={'Content-Type':'application/json'})
    try:
        response = client.open(req)
    except urllib.error.HTTPError as e:
        response = e
    text = response.read()
    assert response.status == status, (path, response.status, text)
    count += 1
    return json.loads(text) if text else None

uid = 'basic' + uuid.uuid4().hex[:10]
user = dict(userId=uid,password='study1234',name='기본회원',age=25,height=170,weight=65,
            smoking='N',drinking='N',diseaseList=['고혈압'],address='서울')
try:
    call('GET','/api/users/me',status=401)
    result=call('POST','/api/users',user,201)
    assert result['userId']==uid and result['password'] is None
    call('POST','/api/users/login',dict(userId=uid,password='wrong'),401)
    call('POST','/api/users/login',dict(userId=uid,password='study1234'))
    assert call('GET','/api/users/me')['diseaseList']==['고혈압']
    user.update(name='수정회원',password='',diseaseList=['당뇨병'],weight=66)
    assert call('PUT','/api/users/me',user)['weight']==66
    assert call('GET','/api/users/me')['name']=='수정회원'
    assert call('GET','/api/diseases')
    assert len(call('GET','/api/foods'))==30
    foods=call('GET','/api/foods?keyword=%EA%B9%80%EB%B0%A5')
    food=foods[0]
    assert call('GET',f"/api/foods/{food['foodId']}")['name']==food['name']
    assert call('GET','/api/diets')==[]
    body=dict(date='2026-11-13',type='점심',foods=[dict(foodId=food['foodId'],amountG=200)])
    diet=call('POST','/api/diets',body,201); did=diet['id']
    assert diet['foods'][0]['calories']==food['calories']*2
    assert call('GET',f'/api/diets/{did}')['userId']==uid
    result=call('GET',f'/api/diets/{did}/analysis')
    assert result['totalCalories']==round(food['calories']*2,1)
    assert result['complete'] and 0<=result['score']<=100
    assert len(call('GET','/api/diets'))==1
    body.update(type='저녁',foods=[dict(foodId=food['foodId'],amountG=100)])
    assert call('PUT',f'/api/diets/{did}',body)['type']=='저녁'
    assert call('GET',f'/api/diets/{did}')['foods'][0]['calories']==food['calories']
    call('DELETE',f'/api/diets/{did}',status=204)
    call('GET',f'/api/diets/{did}',status=404)
    assert call('GET','/api/diets')==[]
    # 탈퇴 시 남은 식단도 삭제되어 같은 아이디로 재가입해도 기록이 없어야 합니다.
    call('POST','/api/diets',body,201)
    call('POST','/api/users/logout',status=204)
    call('GET','/api/users/me',status=401)
    call('POST','/api/users/login',dict(userId=uid,password='study1234'))
    call('DELETE','/api/users/me',status=204)
    call('GET','/api/users/me',status=401)
    user['password']='study1234'
    call('POST','/api/users',user,201)
    call('POST','/api/users/login',dict(userId=uid,password='study1234'))
    assert call('GET','/api/diets')==[]
    spec=call('GET','/v3/api-docs')
    assert '/api/diets/{id}/analysis' in spec['paths']
    assert 'UserRequest' not in spec['components']['schemas']
    print('PASS basic API checks:',count)
finally:
    call('POST','/api/users/login',dict(userId=uid,password='study1234'))
    call('DELETE','/api/users/me',status=204)

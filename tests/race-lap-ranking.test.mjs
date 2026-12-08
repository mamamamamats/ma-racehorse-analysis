import test from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';

const {build}=createRequire(import.meta.url)('../race-lap-ranking.js');
function review(number,laps,ref={}){
  return {
    raceId:'race-'+number,
    raceRef:{date:'2026/12/6',venue:'中山',surface:'芝',distance:1200,trackCondition:'良',raceNumber:number,...ref},
    review:'ラップ：'+laps.map(time=>time.toFixed(1)).join('-')
  };
}

test('fast times rank first, and the average of the two half rankings is itself ranked',()=>{
  const [group]=build([
    review(1,[10,10,10,12,12,12]),
    review(2,[12,12,12,10,10,10]),
    review(3,[11,11,11,11,11,11]),
    review(4,[10,10,10,10,10,10]),
    review(5,[13,13,13,13,13,13])
  ]);
  const [a,b,c,d,e]=group.rows;
  assert.deepEqual(a.ranks.total,{place:2,percent:50});
  assert.deepEqual(a.ranks.front,{place:1,percent:20});
  assert.deepEqual(b.ranks.back,{place:1,percent:20});
  assert.equal(a.load,45);
  assert.deepEqual(a.ranks.load,{place:2,percent:40});
  assert.deepEqual(b.ranks.load,a.ranks.load);
  assert.deepEqual(c.ranks.load,{place:4,percent:70});
  assert.deepEqual(d.ranks.load,{place:1,percent:10});
  assert.deepEqual(e.ranks.load,{place:5,percent:90});
});

test('each course and going has its own field, age and class do not affect grouping',()=>{
  const laps=[12,12,12,12,12,12];
  const groups=build([
    review(1,laps,{grade:'un'}),review(2,laps,{grade:'g1'}),
    review(3,laps,{venue:'阪神'}),review(4,laps,{surface:'ダート'}),
    review(5,laps,{trackCondition:'稍重'}),review(6,[...laps,12],{distance:1400})
  ]);
  assert.deepEqual(groups.map(group=>group.rows.length),[2,1,1,1,1]);
  assert.deepEqual(groups[0].rows.map(row=>row.ranks.load.percent),[50,50]);
  assert.equal(groups[1].rows[0].ranks.total.percent,null);
  assert.equal(groups[1].rows[0].load,null);
});

test('uses the latest duplicate, supports structured laps, and omits incomplete courses and laps',()=>{
  const prior={...review(1,[6,12,12,12,12,12],{distance:1100}),updatedAt:'2026-12-06'};
  const latest={
    ...prior,raceId:'replacement',updatedAt:'2026-12-07',review:'',
    lapData:{times:[6,12,12,12,12,13],segments:[100,200,200,200,200,200]}
  };
  const bad=[
    review(2,[12,12,12,12,12]),
    review(3,[12,12,12,12,12,12],{trackCondition:''}),
    review(4,[12,12,12,12,12,12],{track:'障害 芝1200m'})
  ];
  const [group,...rest]=build([latest,...bad,prior]);
  assert.equal(rest.length,0);
  assert.equal(group.rows.length,1);
  assert.deepEqual(
    [group.rows[0].total,group.rows[0].front,group.rows[0].back,group.rows[0].interpolated],
    [67,33,34,true]
  );
});

test('horse detail colors use inclusive upper bands, a neutral middle, and separate bottom twenty and five percent bands',()=>{
  const {loadGrade}=createRequire(import.meta.url)('../race-lap-ranking.js');
  assert.deepEqual(
    [null,0,10,10.1,20,20.1,30,50,79.9,80,94.9,95,100].map(loadGrade),
    ['', 'S', 'S', 'A', 'A', '', '', '', '', 'C', 'C', 'D', 'D']
  );
});

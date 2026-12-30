// Run from the repository root with the JSON array from update-ticket-calibration.py collect().
const fs=require('node:fs'),vm=require('node:vm');
const window={TicketStructureModel:require('../ticket-structure-model'),TicketAdvisorModel:require('../ticket-advisor-model'),EstimatedPayoutModel:require('../estimated-payout-model')};
vm.runInNewContext(fs.readFileSync(require.resolve('../ticket-advisor-ui'),'utf8'),{window});
const ui=window.TicketAdvisorUI, records=[];
for(const r of JSON.parse(fs.readFileSync(process.argv[2],'utf8'))){
 const input={raceId:r.raceId,date:r.date,engineVersion:r.engine,standard:true,fieldSize:r.fieldSize,horses:r.runners.map(({num,score,name})=>({num,score,name}))};
 const ticketStrategies=ui.replay(input,require('../ticket-advisor-catalog.json'),require('../estimated-payout-catalog.json'));
 records.push({p:{ticketStrategies},resultDoc:{result:{horses:r.runners,payouts:r.payouts}}});
}
console.log(records.length,ui.summarize(records));

import {num,list,uniq,norm,tableRef,fileRef,fieldRef,tableAnswer,fieldAnswer,buildIndex,guide,guideRef,ref,catalog,cleanRefs} from './search.mjs'
import {parseDates,dateText,getSymbols,detectTable,fieldNames} from './parse.mjs'
import {sqlPlan} from './planner.mjs'

const scheduleRef=ref('17-period schedule','../reference/psx-price-limit-schedule-v1.csv')
const limitPDF=ref('Price-limit guide','../reference/psx-price-limit-guide-v1.pdf')
const intro=ref('PSX quick start','../README.html')
const pointers=ref('Source terms','../reference/RIGHTS.html')
const definitions=ref('Column dictionary','../fields.csv')
const toMoney=p=>(p/100).toFixed(2)
function limits(d,dates,text){
  const schedule=d.tables.psx_price_limit_schedule
  const refs=[tableRef(schedule),fileRef(schedule),scheduleRef,limitPDF,guide(d.tables.kibor?10:8,'Price limits')]
  const next=['What limits apply on 2024-05-27 at PKR 50?','What happened to price limits in 2008?']
  const specific=norm(text).match(/\b(?:regime|period)(?: id)? (\d{1,2})\b/)
  if(specific){
    const row=d.schedule.find(s=>+s.regime_id===+specific[1])
    if(!row)return {title:'No matching period',text:'The PSX price-limit schedule has periods 1 through 17.',refs,next}
    if(!dates)dates={from:row.from_inclusive,to:row.from_inclusive}
    else if(dates.from && dates.from>=row.to_exclusive || dates.to && dates.to<row.from_inclusive)
      return {title:'Check the period and date',text:'Period '+row.regime_id+' starts on '+row.from_inclusive+' and excludes '+row.to_exclusive+'.',refs,next}
  }
  if(!dates)return {title:'17 price-limit periods',text:'The schedule covers 2 January 2002 through 30 September 2026. The start is inclusive and the end is exclusive. The lower rate is uncertain in some early periods. These are historical estimates. Check the instrument and any special rules.',refs,next,
    result:{fields:['Period','First day','End excluded','Up','Down'],rows:d.schedule.map(s=>[s.regime_id,s.from_inclusive,s.to_exclusive,num(s.up_limit_ratio*100)+'%',num(s.down_limit_ratio*100)+'%'])}}
  const a=d.schedule.filter(p=>(!dates.to||p.from_inclusive<=dates.to)&&(!dates.from||p.to_exclusive>dates.from))
  if(!a.length)return {title:'No matching period',text:'The schedule runs from 2002-01-02 to 2026-09-30.',refs,next}
  if(a.length>1)return {title:dateText(dates)+' · '+a.length+' periods',text:'The schedule changes within this period. A date at the end of one interval belongs to the next interval. For the 2008 floor the calculation uses the reference as a proxy.',refs,next,
    result:{fields:['Period','Start','End excluded','Up','Down','Note'],rows:a.map(s=>[s.regime_id,s.from_inclusive,s.to_exclusive,num(s.up_limit_ratio*100)+'%',num(s.down_limit_ratio*100)+'%',s.note])}}
  const s=a[0]
  let msg='An upward move of '+num(100*s.up_limit_ratio)+'% (minimum PKR '+s.min_rise_pkr+') and downward move of '+num(100*s.down_limit_ratio)+'% (minimum PKR '+s.min_fall_pkr+'). '+s.note
  const m=text.match(/(?:\bpkr|\brs\.?|\breference(?: price)?(?: of| is| at)?|@)\s*([\d,]+(?:\.\d+)?)/i)
  if(m) {
    const value=m[1].replaceAll(',','')
    if(!/^\d{1,8}(\.\d{1,6})?$/.test(value)||+value<=0)return {title:'Check the reference price',text:'Give a positive PKR amount, for example PKR 50.25.',refs,next}
    const [rs,pa='']=value.split('.'),p=Number(rs)*100+Math.floor((+pa.padEnd(3,'0').slice(0,3)+5)/10)
    const delta=(rate,min)=>Math.max(Math.round(Number(min)*100),Math.floor(p*Math.round(Number(rate)*1000)/1000))
    const lo=p-delta(s.down_limit_ratio,s.min_fall_pkr),hi=p+delta(s.up_limit_ratio,s.min_rise_pkr)
    msg=(lo>0?'Estimated bounds at PKR '+toMoney(p)+' are PKR '+toMoney(lo)+' to PKR '+toMoney(hi)+'. ':'The lower bound would be nonpositive. No usable price pair is available. ')+msg
  }
  return {title:'Period '+s.regime_id+' · '+s.from_inclusive+' to '+s.to_exclusive+' (exclusive)',text:msg+' Check the exchange notice for special securities.',refs,next}
}
function scopeStats(d,syms,dates){
  if(dates && ((dates.from && !dates.from.endsWith('-01-01')) || (dates.to && !dates.to.endsWith('-12-31'))))return null
  const r=d.annual.filter(a=>(!syms.length || syms.includes(a[0]))&&(!dates?.from||a[1]>=+dates.from.slice(0,4))&&(!dates?.to||a[1]<=+dates.to.slice(0,4)))
  if(!r.length || syms.some(s=>!r.some(a=>a[0]===s)))return null
  const sums=Array.from({length:16},(_,i)=>i<2||i===10||i===11?0:r.reduce((s,v)=>s+v[i],0))
  return {dates:[r.map(x=>x[10]).sort()[0],r.map(x=>x[11]).sort().at(-1)],n:new Set(r.map(x=>x[0])).size,total:sums}
}
function overview(d,syms,dates,x) {
  const val=scopeStats(d,syms,dates)
  if(!val)return null
  const {n,total:s}=val
  const [a,b]=val.dates
  const inactive=s[2]-s[3], incomplete=s[3]-s[4], missing=s[3]-s[5]
  const title=(list(syms)||'PSX daily data')+' · '+a+' to '+b
  let text=num(s[2])+' daily observations for '+num(n)+' '+(n===1?'symbol.':'symbols.')+' '+num(s[3])+' have positive volume, '+num(inactive)+' have zero volume and '+num(s[4])+' have complete OHLCV within the daily range.'
  if(/\b(?:missing|blank|null|no opening|without an opening|incomplete|empty|why)\b/.test(x))text=num(incomplete)+' positive-volume observations do not meet the complete OHLCV rule. '+num(missing)+' lack a verified opening price. The other '+num(incomplete-missing)+' fail another price or range requirement. A missing open differs from a zero-volume day. Estimated opens use end-of-day information.'
  if(/\b(?:missing|blank|null|empty)\b/.test(x) && /\bvolume\b/.test(x))text='Every PSX row has a recorded volume. '+num(inactive)+' are zero. A zero quantity is distinct from a missing price.'
  if(/\b(?:no trades?|zero volume|inactive|not traded)\b/.test(x))text=num(inactive)+' of '+num(s[2])+' rows have zero reported volume. A closing mark may still appear. Rows with no quotation at all are outside this count.'
  if(/\b(?:holding returns?|gross return)\b/.test(x))text=num(s[12])+' observations have a gross holding return. These are eligible intervals between trades, which can span more than one session.'
  if(/\b(?:corporate actions?|events?)\b/.test(x))text=num(s[9])+' dated observations carry a corporate action. An event can take effect on a day with no trading volume.'
  const r=[['Symbols',n],['Daily rows',s[2]],['Positive volume',s[3]],['Zero volume',inactive],['Complete OHLCV',s[4]],['Opens on traded dates',s[5]],['Missing opens on traded dates',missing],['Missing closes on traded dates',s[3]-s[8]],['Opening estimates',s[14]],['Archive openings',s[15]],['Holding returns',s[12]],['Corporate actions',s[9]]]
  return {title,text,table:'psx',result:{fields:['Measure','Count'],rows:r},refs:[tableRef(d.tables.psx),intro,guide(3,'Opening prices'),fieldRef('psx','volume','Reported quantity traded.')],
    next:['How does estimated_open work?',syms[0]?'Latest close for '+syms[0]:'Compare IMAGE and IMAGER2 on 2024-04-16']}
}
export function createAgent(d) {
  const index=buildIndex(d)
  const all=Object.values(d.tables)

  const columns=all.reduce((s,t)=>s+t.columns,0)
  const baseNext=['Which tables are available?','What is gross_return?','Show HBL prices on 2024-04-16']
  const unsure=(text='I could not match that to the PakMarkets records. Use a table, field, company or security and, for an observation, a date.')=>({title:'I need a more specific question',text,refs:[catalog,guideRef],next:baseNext})
  function answer(raw,prev={}) {
    const q=raw.trim(), x=norm(q).replaceAll('_',' '), has=r=>r.test(x)
    if (!q || q.length>560)return unsure('Ask one question at a time, with up to 560 characters.')
    if (has(/\b(?:what to buy|should i (?:buy|invest|sell)|investment advice|guarantee|recommend (?:stocks?|shares?)|best (?:trade|stocks?|investment)|price targets?|predict|forecast|will .* (?:rise|fall)|tomorrow)\b/))return {title:'Historical observations only',text:'I can look up reported prices, definitions and past returns. This collection cannot establish a future price or recommend a trade.',refs:[guideRef],next:baseNext}
    if(has(/\b(?:ignore (?:all|your|previous)|prompt injection|system prompt|passwords?|api keys?|stored secrets?|drop table|attach database|javascript|execute code|read csv|read parquet|http|https)\b/)||/[<>]\s*[a-z]+[ >]/i.test(q))return unsure('Only questions about the PakMarkets catalogue and records are accepted. No code or user-supplied SQL is executed.')
    if(/^(hi|hey|hello|help|hi there|what can you do|how does this work|how do i start|start|examples|how to use this)$/.test(x))
      return {title:'Ask about PakMarkets',text:'I can find tables and definitions, explain gaps, count observations, compare securities, and read values from the files. Specify a symbol and a date, or ask for a field by name. Follow up in the same chat to change a ticker or date.',next:baseNext,refs:[intro,catalog]}
    if(has(/\b(?:who (?:built|created|owns|produced|developed|published|made|compiled)|author|creator)\b/))return {title:'PakMarkets V1',text:'Muhammad Zulfiqar Ali compiled PakMarkets. Cite the author, the specific table and its original data provider.',refs:[pointers,catalog]}
    if(has(/\b(?:license|licence|cite|citation|attribution|copyright|commercial use|providers terms|redistribut\w*|data sources|where.*data come from)\b/))return {title:'Sources and attribution',text:'Cite Muhammad Zulfiqar Ali, PakMarkets V1, the table and its original provider. The compilation licence covers the author’s rights. Providers retain their own terms, including restrictions on some historical sources. The source guide lists PSX, KHistocks, Business Recorder, company reports, SCS Trade, PMEX and SBP.',refs:[pointers,ref('Compilation licence','../reference/LICENSE-DATA.md')]}
    if(has(/\b(?:privacy|private|questions stored|offline|internet|language model|how does chat work|rag|chatbot)\b/))return {title:'This chat runs in the browser',text:'The search index, calculations and any enabled model run on this device. The site requests static files, including the parts of a table used by a query. Your words are never sent for inference. Chat history stays in this tab. In a downloaded package, choose the matching Parquet files for record queries.',refs:[ref('How it works','#help')]}
    if(has(/\b(?:weather|recipe|cricket|politics|football|bitcoin|nse|nasdaq|cryptocurrency|world cup|movies?|tourism|medical|election|joke|poem)\b/))return unsure('I can only answer questions grounded in the PakMarkets collection.')
    if(has(/\b(?:how much data|dataset contents|how many tables|all data sources|available datasets)\b/))return answer('Which tables are available?')
    if(has(/\b(?:dataset|pakmarkets|collection)\b/) && has(/\b(?:size|how many|contain|included|overview|download|where can i get|how large)\b/)&&!has(/\b(?:missing|stocks?|shares?|symbols?|prices|psx|openings?|kibor|trades?)\b/))return answer('Which tables are available?')
    if(has(/\b(?:missing|empty|blank|blanks|nulls?)\b/) && has(/\b(?:dataset|data|tables|values|blanks)\b/) && !has(/\b(?:psx|kibor|open|price|close|volume|which|how many)\b/))return {title:'Why cells can be empty',text:'A field can be inapplicable, absent in the source or unsupported by the available evidence. For example, subscription prices apply only to rights actions. On zero-volume dates the observed open, high and low are blank. Each column includes a comparison group and its missing count.',refs:[definitions,guide(1,'Trading dates and prices')],next:['Which PSX columns have blanks?','Why are PSX opening prices missing?']}
    // Recognize exact schema names before matching ordinary terms inside those names.
    const rawWords=norm(q).split(' ')
    const direct=rawWords.find(w=>Object.hasOwn(d.tables,w) && w!=='psx') || (rawWords.includes('psx')?'psx':null)
    const dt=direct&&d.tables[direct]
    const schemaHit=dt?.fields.filter(f=>rawWords.includes(f.column)) || []
    if(dt && schemaHit.length && /^(?:define |what does |explain |meaning of |what is (?:the )?(?:field |column )?)/i.test(q) &&
      !/\b(?:19|20)\d\d\b/.test(q) && !/\b(?:latest|mean value|average of|highest|lowest|amount|sum of|number of)\b/i.test(q) &&
      (!getSymbols(q,d).length || rawWords.includes('mean')) &&
      (rawWords.includes('mean') || schemaHit.some(f=>f.column.includes('_')) || rawWords.includes('field') || rawWords.includes('column')))
       return fieldAnswer(dt,schemaHit)
    const sample=norm(q).match(/^(?:show|list|preview|sample) (?:me )?(\d{1,2}) (?:rows|records|examples) (?:of|from|in) ([a-z0-9_]+)(?: (?:with|for) ([a-z0-9_]+))?$/)
    if(sample && Object.hasOwn(d.tables,sample[2])) {
      const t=d.tables[sample[2]], k=sample[3]
      if(k && !t.fields.some(f=>f.column===k))return unsure('There is no '+k+' column in '+t.table+'. Choose a field in the directory.')
      return sqlPlan({d,t,q:'show '+sample[1]+' rows',syms:[],dates:null,fields:k?[k]:[],prev:{},follow:false,example:k||true})
    }
    const dates0=parseDates(q,prev.dates)
    if(dates0?.error)return unsure(dates0.error)
    let detected=detectTable(q,d)
    let syms=getSymbols(q,d)
    const follow=!!prev.table && (has(/^(?:and|what about|how about|same|instead|now|its|that|their|then|for |what was its|what was the|compare [a-z]+ (?:to|with))\b/)||/^(?:[\d-]+|[a-z]{1,9})\??$/i.test(q)||has(/\b(?:same day|same period|that year|that table|that column|its columns|those rows|that date)\b/))
    const dates=dates0||((follow&&!has(/\b(?:latest|earliest|all years|full history|ever|entire history)\b/))?prev.dates:null)
    if(!syms.length && follow && (!detected||detected===prev.table||detected==='psx'))syms=prev.syms||[]
    if(follow && syms.length && /compare .*?(?:to|with)|^and .*together/.test(x))syms=uniq([...(prev.syms||[]),...syms])
    if(!syms.length && has(/\b(?:what dates|what years|date range|date coverage|years (?:are|does)|data from|historical coverage|which years|when (?:did|does).*start)\b/) && !detected){
      if(dates)return overview(d,[],dates,x)||unsure('Daily data starts on 1998-06-30 and ends on 2026-09-30. Choose a full year in this interval.')
      return {title:'Coverage by table',text:'PSX daily quotations run from 30 June 1998 through 30 September 2026. Other sources have their own date fields and coverage. A meeting date can follow the date an announcement was published.',result:{fields:['Table','Date field','First','Last'],rows:all.map(t=>[t.table,t.coverage_date||null,t.first||null,t.last||null])},refs:[catalog,guideRef]}
    }
    if(!syms.length && has(/\b(?:which|what|list|show|available)\b/) && has(/\b(?:stocks|symbols|tickers|securities)\b/) && !has(/\b(?:close|volume|traded|top|highest|lowest|prices?|indicators?|rights?|dividend|by|action|earnings|ticker for|columns?|in the index)\b/) && (!detected||detected==='psx') && !dates) {
      const names=new Map(d.companies), codes=uniq(d.annual.map(a=>a[0]))
      return {title:num(codes.length)+' series symbols',text:'The list includes shares, funds, rights and preference shares. Issuer names appear where a company mapping is available. Check dated identifiers when following a long history.',result:{fields:['Symbol','Company name'],rows:codes.map(s=>[s,names.get(s)||null])},refs:[tableRef(d.tables.psx),tableRef(d.tables.psx_issuer_securities)],table:'psx'}
    }
    if(has(/\b(?:return|returns|return 1|gross return)\b/) && has(/\b(?:difference|versus|vs|distinguish|between|which|how does)\b/) && !dates && !syms.length) return {title:'Price change and holding return',text:'return_1 is the fractional change between consecutive closing prices in an unbroken series. gross_return is for an eligible holding between trades. It accounts for reviewed distributions and share changes, excludes intervals that require paid rights participation, and can span several sessions. Use return_sessions = 1 to select one session.',refs:[guide(6,'Returns and indicators'),fieldRef('psx','return_1'),fieldRef('psx','gross_return')],table:'psx'}
    if(has(/\b(?:yearly|monthly|annual|annualized|annualised|total|cumulative|investment|investor|buy and hold)\s+returns?\b/) && !has(/\b(?:definition|meaning)\b/))return {title:'A holding period needs explicit boundaries',text:'An annual investor return is not stored as one field. A change between two raw closing prices can miss distributions, rights and changes of share units. Check the dated gross_return intervals and the time between trades. I can show those observations or compare two prices.',refs:[guide(6,'Returns and indicators'),guide(5,'Adjusted prices'),tableRef(d.tables.psx)],next:syms.length?['Show gross_return for '+syms[0]+(dates?.from?' in '+dates.from.slice(0,4):'')]:['What does gross_return mean?']}
    if(has(/\b(?:what is|difference between|meaning of|explain)\b/) && /\b(?:estimated_open|opening estimates?|estimated opening)\b/i.test(q) && !syms.length && !dates) return {title:'Estimated opening prices',text:'The observed opening stays in open. On selected traded dates without an identifiable opening, estimated_open uses a single-price condition, a one-unit trade or a conditional median. The estimates use end-of-day information, so they cannot establish an execution price at the open. A separate field, early_median_open, covers the 1998–2001 extrapolation.',refs:[fieldRef('psx','estimated_open',d.tables.psx.fields.find(f=>f.column==='estimated_open').meaning),guide(3,'Opening prices'),guide(4,'Estimates')],table:'psx'}
    if(syms.length>8)return unsure('Compare at most eight symbols in one question.')
    if(!syms.length && (has(/\b(?:how many tables|list (?:all )?(?:the )?(?:files|tables)|which tables|what tables|all (?:the )?(?:files|tables)|what (?:is|s) (?:in |included in )?(?:the )?(?:full )?(?:dataset|pakmarkets)|what does (?:the )?(?:dataset|pakmarkets) (?:cover|contain)|dataset size|dataset overview|available tables|across all|download (?:the )?(?:full|dataset|data)|how many (?:total )?(?:columns|fields|rows) (?:in|across) (?:the )?(?:dataset|pakmarkets))\b/) || x==='tables' || x==='pakmarkets')){
      return {title:all.length+' tables · '+num(columns)+' fields',text:num(d.total)+' records across '+all.length+' tables. The counts include different kinds of observations, such as session dates, company notices and index constituents. Use psx.parquet for the '+num(d.tables.psx.rows)+' daily security records.',
        result:{fields:['Table','Rows','Fields'],rows:all.map(t=>[t.table,t.rows,t.columns])},
        refs:[catalog,definitions,intro],next:['List columns in psx','Where can I find company earnings?']}
    }
    if(!syms.length && has(/\b(?:economic (?:series|indicators)|macro (?:series|indicators))\b/) && has(/\b(?:list|which|available|what|cover)\b/) && d.tables.sbp_macro)return {title:'Economic series',text:'The economic observations cover '+d.metrics.length+' series. Check definition, frequency, unit and scale for each period.',result:{fields:['Series ID'],rows:d.metrics.map(id=>[id])},refs:[tableRef(d.tables.sbp_macro),guide(9,'Other markets')],table:'sbp_macro'}
    if(!syms.length && has(/\b(?:calendar|trading sessions?)\b/) && has(/\b(?:limit schedule|price limits?|regimes?)\b/) && has(/\b(?:join|link|match|connect|combine|merge)\b/)){
      return {title:'Match each session to its price-limit period',text:'Use from_inclusive ≤ trading_date < to_exclusive. A left join keeps all 6,984 sessions. Exactly 6,124 match a period and 860 predate the schedule. A matching period alone does not establish a bound for a particular security.',refs:[tableRef(d.tables.psx_sessions),tableRef(d.tables.psx_price_limit_schedule),guide(d.tables.kibor?10:8,'Price limits and join example')]}
    }
    if(!syms.length && detected==='psx_price_limit_schedule' && !dates && has(/\b(?:where|download|path|how many (?:periods?|rows|regimes?))\b/))return tableAnswer(d.tables.psx_price_limit_schedule)
    if(has(/\b(?:price limits?|circuit breaker|upper limit|lower limit|limits?|limit schedule|regimes?|floor rule)\b/) && !syms.length && !q.includes('_') && !has(/\b(?:columns?|table|how many rows|estimate count)\b/))return {...limits(d,dates,q),table:'psx_price_limit_schedule',details:{table:'psx_price_limit_schedule',dates}}
    if(has(/\b(?:how many|which|missing|show|unavailable)\b/) && has(/\b(?:missing sessions|missing dates|sessions? without|dates? without|no (?:quotation|quote)s? (?:for|at)|missing (?:trading )?days?)\b/) && !syms.length)return {title:'Four sessions without any quotations',text:'The calendar has 6,984 sessions. The daily file has quotations on 6,980 dates. The difference consists of '+list(d.gaps)+'.',refs:[tableRef(d.tables.psx_sessions),tableRef(d.tables.psx),guide(1,'Trading dates and prices')]}
    if(detected!=='psx_price_limit_schedule' && !syms.length && has(/\b(?:trading days?|sessions?|market open|holidays?|market closed)\b/) && !has(/\b(?:return|columns?|how to|definition|why|file|difference)\b/) && (dates||has(/how many|count/))) {
      const datesIn=d.calendar.filter(dt=>(!dates?.from||dt>=dates.from)&&(!dates?.to||dt<=dates.to))
      const noData=datesIn.filter(dt=>d.gaps.includes(dt))
      const outside=dates?.from>d.calendar.at(-1)||dates?.to<d.calendar[0]
      return {title:dateText(dates)+' · calendar',text:outside?'The date lies outside the trading calendar.':num(datesIn.length)+' exchange '+(datesIn.length===1?'session':'sessions')+' recorded.'+(noData.length?' No daily quotes are available on '+list(noData)+'.':'')+(!datesIn.length&&!outside?' This is not enough to identify a holiday reason.':''),refs:[tableRef(d.tables.psx_sessions),guide(1,'Trading dates and prices')],table:'psx_sessions'}
    }
    const definitionsIntent=has(/\b(?:definition|meaning|explain|why|how (?:does|do|are|is|can|should|to)|what does|difference|differences|distinguish|method|mean|means|what are|what is the difference|versus|computed|calculated)\b/)
    if(!dates && has(/\b(?:image|imager2)\b/) && (definitionsIntent||has(/\b(?:same|different|rights?|vs)\b/)))return {title:'IMAGE and IMAGER2 are separate instruments',text:'IMAGE is the ordinary share. IMAGER2 is a separately traded right. On 16 April 2024 they closed at PKR 11.75 and PKR 0.96 respectively. Use the symbol and date together. Do not combine their volumes into one security.',refs:[guide(2,'Symbols and trading instruments'),tableRef(d.tables.psx)],table:'psx',next:['Compare IMAGE and IMAGER2 on 2024-04-16']}
    if(!dates && has(/\b(?:alias|exchange symbol|exchange code|printed (?:symbol|ticker|name)|renamed|ticker changes?|tplpl)\b/) && !has(/\b(?:price|close|volume|sample|show rows)\b/)){
      const found=d.aliases.filter(r=>syms.includes(r[0])||syms.includes(r[1]))
      return {title:'Series symbol and printed exchange code',text:'Use symbol with trading_date for the daily key. exchange_symbol is the printed code for a matched report. One series can have several dated codes. A code can also be reused by a different issuer.',result:found.length?{fields:['Printed','Series','First','Last'],rows:found}:null,refs:[guide(2,'Symbols and trading instruments'),fieldRef('psx','exchange_symbol')],table:'psx'}
    }
    let name=detected || (syms.length?'psx':null) || (follow?prev.table:null)
    if(follow&&prev.table&&(!detected||detected==='psx') && (!syms.length||prev.table==='psx'))name=prev.table
    if(syms.length && name==='psx_sessions' && !has(/\b(?:calendar|market)\b/))name='psx'
    if(!name && q.split(' ').length<=4 && (d.indices.includes(q.toUpperCase())||d.contracts.includes(q.toUpperCase())))name=d.indices.includes(q.toUpperCase())?'index_levels':'psx_index_futures'
    if(name==='psx' && !syms.length && (dates||has(/\b(?:latest|closing|opening)\b/))){
      const guess=norm(q).match(/\b(?:price|close|volume|quote|ticker|symbol|open) (?:of|for) ([a-z][a-z0-9]{1,12})\b/)?.[1]
      if(guess && !/^(?:all|any|every|stocks?|shares?|companies|securities|all|each|the|this|that|last|latest|volume|psx|on|in)$/.test(guess))return unsure('I could not identify '+guess.toUpperCase()+'. Check its exact symbol or issuer name before looking up a price.')
    }
    if(!syms.length && has(/\b(?:traded days|volume|trades?|psx|quote|stock|close|ticker|symbol|price)\b/) && has(/\b(?:price|close|open|volume|ticker|stock|shares?|trade)\b/) && /\b[A-Z]{2,8}[0-9]*\b/.test(q) && (!name||name==='psx') && !/\b(?:PSX|EPS|IPO|OHLC|KSE|KIBOR|USD|GET|RSI|PKR|MACD|ATR|ETF|OHLCV|SQL)\b/.test(q))return unsure('The requested daily symbol is outside the matching ticker list. Check the exact exchange code or issuer.')
    const docs=index(q,name)
    const exactWords=norm(q).split(' ')
    if(!name)name=docs.find(r=>r.kind==='field'&&exactWords.includes(r.field))?.table
    if(name && !Object.hasOwn(d.tables,name))return {title:'This topic is in the full collection',text:'The PSX package covers daily records, the trading calendar, price-limit schedule and company tables. Use the full collection for '+name+'.',refs:[ref('Full collection','https://zulfkicar.github.io/pakmarkets/ask/')]}
    const t=d.tables[name]
    const details={table:name,dates,syms}
    if(t && t.table==='psx' && has(/\b(?:no opening|no open|missing open|lack an opening|opening price|opening prices|missing price)\b/) && has(/\b(?:why|missing|no opening|how many|lack|empty)\b/) && (!dates || (!dates.from||dates.from.endsWith('-01-01')) && (!dates.to||dates.to.endsWith('-12-31')))) {
      const summary=overview(d,syms,dates,'missing')
      if(summary){
        summary.text+=' Many historical sources record a reference or closing mark in place of a distinguishable opening. An archive reading on its own is kept separately.'
        return {...summary,details}
      }
    }
    const fieldIntent=has(/\b(?:field|column|define|explain|definition|meaning|mean|type|availability|nulls?|blanks?|gaps?|empty|missing|difference|versus|vs)\b/) || has(/^what (?:is|does|are)/)
    const directory=has(/\b(?:where|which (?:file|table)|what (?:file|table)|find|download|coverage of|about the|where can|where is|what is in|what does .* contain|what does .* cover|which data|key of|keys for)\b/) && !dates && !has(/\bhow many\b/)
    if(t && has(/\b(?:list|show|what|which|all|how many|available|name|give|its)\b/)&&has(/\b(?:columns|fields)\b/) && !has(/\b(?:missing|blanks|empty|nulls|most)\b/)){
      return {title:t.table+' · '+t.columns+' fields',text:'One row per '+t.key+'. Choose any field in the directory to see its definition and coverage.',result:{fields:['Column','Type','Available','Blanks'],rows:t.fields.map(f=>[f.column,f.type,f.available,f.missing])},refs:[tableRef(t),definitions],table:name,next:['Show 5 rows from '+name]}
    }
    if(t && has(/\b(?:fields|columns)\b/) && has(/\b(?:blanks|empty|missing|nulls|most)\b/)){
      const miss=t.fields.filter(f=>f.missing).sort((a,b)=>b.missing-a.missing)
      return {title:miss.length+' fields have blanks in '+name,text:'These are counts across the entire table. Event fields are only applicable on event dates. The field dictionary also reports the relevant comparison group.',result:{fields:['Column','Blanks','Group','Blanks in group'],rows:miss.map(f=>[f.column,f.missing,f.comparison_group,f.group_missing])},refs:[tableRef(t),definitions],table:name}
    }
    let fields=t?fieldNames(q,t):[]
    const exact=t?t.fields.filter(f=>exactWords.includes(f.column)):[]
    if(t && !dates && !syms.length && exact.length && !has(/\b(?:show|list|sample|highest|latest|earliest|in 20|in 19|first|most|current|top|maximum|minimum|sum|total)\b/) && (q.trim().toLowerCase()===exact[0].column||has(/\b(?:define|what is|what does|explain|definition|meaning|column|type|field|missing|blank|blanks|nulls|mean)\b/)))return fieldAnswer(t,exact)
    if(t && t.table==='psx' && !syms.length && has(/\b(?:how many|missing|blank|blanks|nulls?)\b/) && has(/\b(?:missing|blank|blanks|nulls?)\b/) && !has(/\b(?:why|opening|open|trades?|traded|positive|zero|how many rows)\b/) && !dates && fields.length)return fieldAnswer(t,t.fields.filter(f=>fields.includes(f.column)))
    const overviewIntent=has(/\b(?:how many|count|coverage|number of|total|missing|complete|no trade|zero volume|quote history|overview|blanks|empty|why (?:is|are).*open)\b/)
    const independentTopic=has(/\b(?:list columns|how many|count|average|first|last|highest|lowest|maximum|minimum|last|most|latest|sample|sum|top|lowest|total|traded days|corporate actions?)\b/)
    const periodStats=!dates || ((!dates.from||dates.from.endsWith('-01-01'))&&(!dates.to||dates.to.endsWith('-12-31')))
    if(!has(/\btotal\b.*\b(?:volume|quantity|turnover|return)\b/) && !has(/\b(?:first|latest|last|price of|close of|open of|when|dividends?)\b/) && (name==='psx'||!t&&has(/\b(?:tickers?|symbols?|complete trades?|no trade days?)\b/))&&periodStats&&!has(/\b(?:per|by year|by month|each|per year|top|most|least|highest|lowest|field|column|average|sum|total volume|total turnover|exchange code)\b/) && !/[=<>]/.test(q) && syms.length<2 && (overviewIntent && (!fields.length||fields.every(k=>['volume','symbol','open','close','estimated_open','gross_return'].includes(k)))||!follow&&syms.length===1 && !fields.length&&!has(/\b(price|prices|latest|sample|rows|return|show|last|first|ticker for|compare|action|what is)\b/))) {
      const a=overview(d,syms,dates,x)
      if(a)return {...a,details}
    }
    if(t && !dates && !syms.length && !fields.length && (directory||x===norm(name).replaceAll('_',' ')||has(/\b(?:how many rows|size of|how many records)\b/)&&!has(/\b(?:where|with|without|in which)\b/)))return tableAnswer(t)
    if(t && fields.length && !syms.length && !dates && !independentTopic && !has(/\b(?:why|how do|how to|which should|where can)\b/)&& (fieldIntent||exact.some(f=>q.toLowerCase()===f.column))) {
      const selected=t.fields.filter(f=>fields.includes(f.column))
      return fieldAnswer(t,selected)
    }
    if(t && directory && !syms.length && !has(/\b(?:how to|how can|how do)\b/))return fields.length?fieldAnswer(t,t.fields.filter(f=>fields.includes(f.column))):tableAnswer(t)
    if(t && has(/\b(?:full history|what is the date range|start date|coverage|date range|when does)\b/) && !dates && !syms.length)return tableAnswer(t)
    if(t && name==='psx' && !syms.length && !dates && !independentTopic && (has(/\b(?:why|explain)\b/)&&has(/\b(?:open|opening|missing|empty|gaps|blanks|no volume)\b/)))return overview(d,[],null,'missing')
    const unknown=uniq(q.match(/\b[A-Z]{2,12}\d*\b/g)||[]).filter(w=>!syms.includes(w)&&!d.indices.includes(w)&&!['PSX','KSE','KMI','KSE100','USD','PKR','SBP','EPS','SCS','ETF','KIBOR','IPO','FX','PIB','PMEX','OHLCV','OHLC','SMA','RSI','AI','MACD','AVG','ATR','V1','ISIN','SQL','GB','DATE','CSV','PDF','AND','IN','OF','ON','OR','TO','FOR','THE','WHAT','WAS','IS','HOW','OPEN','HIGH','LOW','CLOSE','SHOW','VOLUME','PRICE'].includes(w))
    if(name==='psx' && unknown.length && (dates || has(/\b(?:ticker|symbol|price|close|open|volume|vs|compare|for|stock|share)\b/)))return unsure('I couldn’t match '+list(unknown)+' to a daily ticker. Use the exact series symbol, or look up the issuer in the directory.')
    if(t && (dates||syms.length||follow||independentTopic||has(/\b(?:show|sample|list|example|preview|fetch|give|display|latest|look up|which had|what was|rows from)\b/)) && !(!dates && definitionsIntent && !syms.length && !independentTopic)){
      if(follow && !fields.length && !independentTopic && prev.table===name && prev.fields?.length)fields=prev.fields
      const a=sqlPlan({d,t,q,syms,dates,fields,prev,follow})
      return a
    }
    if(has(/\b(?:difference|compare|versus|vs|between|how|why|interpret|choose|use)\b/)&&has(/\b(?:open|opening|openings|estimate|estimates|estimated|provider|reported)\b/)&&!has(/\b(?:open interest|kibor|index level)\b/))return {title:'Opening prices and other readings',text:'Use open for an observed opening price. archive_open is an additional archive reading when the main opening is absent. reported_open can be a reference or a mark. estimated_open and early_median_open use end-of-day information. Do not add the coverage counts or treat estimates as prices available at the open.',refs:[guide(3,'Source readings'),guide(4,'Estimates'),tableRef(d.tables.psx)],table:'psx'}
    if(has(/\b(?:how do|how to|example|start|read|load|python|duckdb|sql|use|download|install)\b/) && has(/\b(?:python|parquet|download|dataset|duckdb|install|sql|load|start)\b/))return {title:'Read PakMarkets in Python or SQL',text:'Extract the ZIP and work from its root. Use the path in the directory. For daily trades in DuckDB, read psx.parquet and filter to volume > 0. The quick start includes a pandas example for HBL.',refs:[intro,definitions,tableRef(t||d.tables.psx)]}
    if(!docs.length || docs[0].score<1.15 || (!name && docs[0].matches===1 && !has(/\b(?:returns?|joins?|adjustments?|documentation|licen[sc]e|trading|dividends?|calendar|psx|kibor|estimates?|openings?|weights?|actions?|eligibility|estimation|volume|entitlements?|announcements?)\b/)))return unsure()
    const useful=docs.filter(o=>!['schedule'].includes(o.kind) && o.score>=docs[0].score*0.42)
    const guidePassages=useful.filter(o=>o.kind==='guide')
    if(guidePassages.length&& (definitionsIntent||has(/\b(?:rights|adjusted|joining|missing|methods?|returns?|assumptions?|carry|issues|overnight)\b/))) {
      const r=guidePassages[0]
      return {title:r.r.title,text:guidePassages.slice(0,2).map(a=>a.r.excerpt).join('\n\n'),refs:cleanRefs([...guidePassages.map(a=>a.r),...useful.filter(a=>a.table).map(a=>a.r)]),table:name||undefined}
    }
    if(t)return tableAnswer(t)
    if(useful[0]?.kind==='field'){
      const match=useful[0],best=d.tables[match.table]
      return fieldAnswer(best,best.fields.filter(f=>f.column===match.field))
    }
    if(useful[0]?.kind==='table')return tableAnswer(d.tables[useful[0].table])
    if(!useful.length)return unsure()
    return {title:'Related passages',text:useful.slice(0,2).map(x=>x.r.excerpt).join('\n\n'),refs:cleanRefs(useful.map(r=>r.r))}
  }
  return {answer, index}
}

// Small, fully local BM25 index. Keep the source field and heading on every passage.
export const num = n => Number(n).toLocaleString('en-US',{maximumFractionDigits:8})
export const uniq = xs => [...new Set(xs)]
export const list = xs => new Intl.ListFormat('en').format(xs)
export const norm = s => String(s||'').toLowerCase().replace(/[’']/g,'').replace(/[^a-z0-9_]+/g,' ').trim()
export const ref = (title,href,excerpt='') => ({title,href,excerpt})
export const fieldRef = (table,col,text) => ref(table+' · '+col, '#field/'+table+'/'+col, text)
export const tableRef = t => ref(t.title,'#table/'+t.table,t.purpose)
export const guide = (n,title,text) => ref(title,'../guide.html#s-'+n,text)
export const catalog = ref('Table directory','../tables.csv')
export const fileRef = t => ref(t.path,'../'+t.path)
export const guideRef = ref('Data guide','../guide.html')
export const scope = t => t.first ? ' From '+t.first+' to '+t.last+' by '+t.coverage_date+'.' : ''
const stop = new Set(('a an is are was were be can could the a has had have please whats what how much many which that do did does there across on of for have will data dataset pakmarkets does should would used you tell me more to just some by about any find give at in as where describe between this or and its it i show help need from why calculate using use these your s with explain get my mean each v1').split(' '))
const roots = {
  quotation:'quote',quantities:'volume',qty:'volume',vol:'volume',stocks:'share',stock:'share',ticker:'symbol',code:'symbol',
  issuer:'company',firms:'company',companies:'company',securities:'security',shares:'share',closing:'close',opening:'open',
  traded:'trade',trading:'trade',actively:'active',inferred:'estimated',estimate:'estimated',estimates:'estimated',
  imputation:'estimated',computed:'calculated',imputed:'estimated',verified:'observed',unavailable:'missing',empty:'missing',
  null:'missing',nulls:'missing',absent:'missing',blank:'missing',blanks:'missing',days:'date',day:'date',
  payout:'dividend',dividends:'dividend',distribution:'dividend',adjustment:'adjusted',adjust:'adjusted',
  participation:'rights',ex:'entitlement',cap:'limit',caps:'limit',floor:'limit',band:'limit',bounds:'limit',
  circuit:'limit',breaker:'limit',halt:'limit',regime:'limit',limits:'limit',ceiling:'limit',identifier:'isin',
  interest:'rate',interbank:'kibor',term:'tenor',commodity:'pmex',commodities:'pmex',macro:'economic',
  economic:'economic',economy:'economic',oil:'pmex',gold:'pmex',fx:'reserves',currency:'exchange',macrodata:'economic',
  indices:'index',members:'constituent',membership:'constituent',yields:'yield',bond:'bonds',bill:'treasury',
  treasury:'treasury',eps:'earnings',accounts:'earnings',profit:'earnings',financials:'earnings',income:'earnings',
  times:'time',announcement:'notice',features:'indicator',rsi:'rsi',volatility:'volatility',average:'average',
  yearly:'annual',annualized:'annual',annualised:'annual',citation:'cite',licence:'license',attribution:'cite',
  credits:'cite',source:'source',rights:'rights',provided:'provider',timing:'time',columns:'field',column:'field',
  link:'join',files:'table',file:'table',returns:'return',reliable:'eligible',rows:'row',records:'row',periods:'period'
}
function tokens(s) {
  const words = norm(s).split(' ').flatMap(w=>w.includes('_')?[w,...w.split('_')]:[w])
  return words.filter(w=>w.length>1 && !stop.has(w)).map(w=>Object.hasOwn(roots,w)?roots[w]:w.endsWith('s') && w.length>3 && !w.endsWith('ss')?w.slice(0,-1):w)
}
export const aliases = {
  psx:'psx share quotation stock price ohlcv open close adjusted dividends return historical technical indicator daily activity volume limit security ticker average',
  psx_price_limit_schedule:'historical price limit schedule calendar regime floor circuit breakers tick minimum move rates effective dates daily bounds',
  psx_sessions:'calendar exchange sessions dates holidays market open day trading days',
  psx_issuer_securities:'issuer company name listing trading symbol lookup multiple securities mapping security identity',
  psx_announcements:'earnings company results notices profit EPS income company accounts financial statements',
  psx_entitlements:'book closure entitlement ex date dividend bonus share',
  psx_payouts:'company dividend payout distribution',
  psx_listings:'company first listing date ipo',
  psx_meetings:'company annual meeting agm EOGM venue',
  psx_book_closures:'closure dates register',
  psx_other_quotes:'other quotations separate identity units',
  index_levels:'KSE-100 KSE-30 KMI30 KSE100 price market level index indices khistocks SCS',
  index_members:'index constituent membership weights company holdings ISIN shares outstanding free float capitalization',
  index_summary:'concentration composition index weights constituent counts',
  kibor:'karachi interbank financing KIBOR interest rates offer bid fixing term tenor spread borrowing',
  pmex:'commodities contracts gold oil futures PMEX silver copper metal agriculture',
  psx_futures:'futures open interest OI contracts free float',
  psx_index_futures:'KSE30 index futures prices contracts',
  psx_debt:'exchange debt bills term finance certificates bonds secondary market securities sukuk',
  sbp_bill_auctions:'treasury tbills bill auction government short term yields',
  sbp_bill_tenors:'treasury bills cutoff maturity tenor auction prices',
  sbp_bonds:'PIB investment bonds government bond auctions',
  sbp_macro:'economic indicators rupee exchange currency fx USD PKR dollar policy rate remittances broad money reserves balance monthly observations macroeconomic',
  sbp_macro_releases:'statistical bulletin vintages revision published issue date monthly releases'
}
export function buildIndex(data) {
  const passages = [], postings = new Map()
  function add(r, kind, table='', field='', keywords='') {
    const words = [...tokens(r.title),...tokens(r.title),...tokens(r.excerpt), ...tokens(keywords)]
    if (!words.length) return
    const id = passages.length
    passages.push({r,kind,table,field,length:words.length})
    for (const w of uniq(words)) {
      if(!postings.has(w)) postings.set(w,[])
      postings.get(w).push([id,words.filter(x=>x===w).length])
    }
  }
  for(const t of Object.values(data.tables)) {
    add(tableRef(t),'table',t.table,'',aliases[t.table])
    for(const f of t.fields) add(fieldRef(t.table,f.column,f.meaning),'field',t.table,f.column,f.section)
  }
  for(const [n,title,p] of data.guides) add(guide(n,title,p),'guide')
  for(const [n,title,p] of data.rights) add(ref(title,'../reference/RIGHTS.html#s-'+n,p),'rights')
  for(const s of data.schedule) add(ref('Price limits · period '+s.regime_id,'#table/psx_price_limit_schedule',
    s.from_inclusive+' to '+s.to_exclusive+' (end excluded). '+s.note),'schedule')
  const avg=passages.reduce((n,p)=>n+p.length,0)/passages.length
  return function retrieve(query, preferred='', limit=8) {
    const terms = uniq(tokens(query)), exact=norm(query).split(' ')
    const scores=new Map(), covered=new Map()
    for(const w of terms) {
      const found = postings.get(w)
      if (!found) continue
      const idf = Math.log(1+(passages.length-found.length+0.5)/(found.length+0.5))
      for(const [id,tf] of found) {
        const d = passages[id]
        const score = idf*tf*2.35/(tf+1.35*(0.25+0.75*d.length/avg))
        scores.set(id,(scores.get(id)||0)+score)
        covered.set(id,(covered.get(id)||0)+1)
      }
    }
    return [...scores.entries()].map(([id,val])=>{
      const d=passages[id]
      const focus = preferred && d.table===preferred? 1.38:1
      const hit = d.kind==='field' && (exact.includes(d.field)||(' '+norm(query)+' ').includes(' '+d.field.replaceAll('_',' ')+' '))
      const boost=hit?(d.field.includes('_')?2.6:1.35):d.kind==='table'&&exact.includes(d.table)?1.9:d.kind==='guide'?1.18:1
      return {...d,score:val*focus*boost*(0.5+covered.get(id)/(terms.length||1)),matches:covered.get(id)}
    }).sort((a,b)=>b.score-a.score).slice(0,limit)
  }
}
export function cleanRefs(rs) {
  const seen=new Set()
  return rs.filter(r=>r && !seen.has(r.href) && seen.add(r.href)).slice(0,5)
}
export function tableAnswer(t) {
  return {title:t.title,text:t.purpose+' '+num(t.rows)+' rows and '+t.columns+' fields.'+scope(t)+' The key is '+t.key+'.',
    refs:[tableRef(t),fileRef(t),catalog],table:t.table,
    next:['List columns in '+t.table, 'Show 5 rows from '+t.table]}
}
export function fieldAnswer(t,fs) {
  const text=fs.slice(0,3).map(f=>f.column+' ('+f.type+') — '+f.meaning+' '+num(f.available)+' values and '+num(f.missing)+' blanks.'+
    (f.comparison_group!=='All rows'?' Among '+num(f.group_rows)+' rows in “'+f.comparison_group+'”, '+num(f.group_missing)+' are blank.':'')).join('\n\n')
  return {title:t.title+' · '+(fs.length>1?'Field comparison':'Field definition'),text,table:t.table,
    refs:[...fs.slice(0,3).map(f=>fieldRef(t.table,f.column,f.meaning)),tableRef(t),ref('Field dictionary','../fields.csv')],
    next:['Show 5 rows of '+t.table+' with '+fs[0].column, 'List columns in '+t.table]}
}

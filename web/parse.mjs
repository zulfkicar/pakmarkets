import {norm,uniq} from './search.mjs'

const monthNames = 'january february march april may june july august september october november december'.split(' ')
const mon = monthNames.map(n=>n+'|'+n.slice(0,3)).join('|')+'|sept'
const dateWord = new RegExp('\\b(?:(\\d{1,2})\\s+)?('+mon+')\\s+(?:(\\d{1,2})\\s+)?(\\d{4})\\b','ig')
const pad = n=>('0'+n).slice(-2)
const iso = (y,m,d)=>[y,pad(m),pad(d)].join('-')
const badDate = {error:'Use a real calendar date such as 2024-04-16. Dates with slashes can be ambiguous.'}
function span(y,m,d) {
  const last=new Date(Date.UTC(y,m||12,0)).getUTCDate()
  if(y<1800 || y>2200 || m!=null && !(m>=1&&m<=12) || d!=null && !(d>=1&&d<=last)) return null
  return [iso(y,m||1,d||1),iso(y,m||12,d||last)]
}
export function parseDates(text, previous) {
  let q=text.toLowerCase().replaceAll(',',' ').replace(/(\d)(?:st|nd|rd|th)\b/g,'$1')
  const parts=[]
  const grab=(match,p)=>{parts.push([p,match]);return ' '.repeat(match.length)}
  if(/\d{1,2}\/\d{1,2}\/\d{2,4}\b/.test(q))return badDate
  q=q.replace(/\b((?:19|20)\d{2})[-/](\d{1,2})(?:[-/](\d{1,2}))?\b/g,(all,y,m,d)=>grab(all,span(+y,+m,d?+d:null)))
  q=q.replace(dateWord,(all,d,m,d2,y)=>grab(all,span(+y,1+monthNames.findIndex(x=>x.startsWith(m.slice(0,3))),d||d2?+(d||d2):null)))
  q=q.replace(/\b(?:19|20)\d{2}\b/g,y=>grab(y,span(+y)))
  if(parts.some(p=>!p[0]))return badDate
  if(/\b(?:today|yesterday|tomorrow|tonight|currently|right now|live price|this week|last month)\b/.test(q))return {error:'PakMarkets is a dated research collection. Ask for the latest available observation or specify a historical date. Daily PSX coverage ends on 2026-09-30.'}
  if(parts.length>2)return {error:'Use one date or a continuous range with two endpoints.'}
  if(parts.length===0) {
    if(previous?.from) {
      if(/\b(next|previous|prior) year\b/.test(q))return parseDates(String(+previous.from.slice(0,4)+(q.includes('next')?1:-1)))
      if(/\b(same (?:day|period|date|year)|then)\b/.test(q))return previous
    }
    return null
  }
  parts.sort((a,b)=>text.toLowerCase().replaceAll(',',' ').indexOf(a[1])-text.toLowerCase().replaceAll(',',' ').indexOf(b[1]))
  let from=parts[0][0][0], to=parts.at(-1)[0][1]
  if(parts.length===2 && !/(?:\b(?:from|to|through|between|until|range|during|thru)\b|\d\s*[-–—]\s*\d)/.test(q.replace(/ +/g,' '))&&!/\d\s*[-–—]\s*\d/.test(text))return {error:'For a date range use “from … to …”. For two individual dates, ask one at a time.'}
  if(parts.length===1 && /\b(?:since|from)\s+(?:\d|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec))/i.test(text))to=null
  if(parts.length===1 && /\b(before|until|through|as of|up to)\b/.test(q)) {
    to=/\bbefore\b/.test(q)?new Date(Date.parse(from)-86400000).toISOString().slice(0,10):to
    from=null
  }
  if(from && to && from>to)return {error:'The start date follows the end date. Check the order of the two dates.'}
  return {from,to}
}
export function dateText(d) {
  return !d?'all dates':d.from===d.to?d.from:!d.from?'through '+d.to:!d.to?'since '+d.from:d.from+' to '+d.to
}

const tableRules=[
  ['psx_price_limit_schedule',/\b(?:limit schedule|limits schedule|limit regimes?|price bands?|regime table|schedule of price limits)\b/],
  ['psx_index_futures',/\b(?:index|kse\s?30)\s+(?:futures?|contracts?)\b|\bkse30 (?:jan|dec|mar|nov)\b/],
  ['psx_debt',/\b(?:debt|debt securities|term finance|secondary market|trad(?:ed|ing) bonds?|psx bonds?)\b/],
  ['psx_other_quotes',/\b(?:other quote|other quotation|separate listing|uncertain unit|supplementary)/],
  ['kibor',/\b(?:kibor|interbank|inter bank|bid offer spread|karachi offered)\b/],
  ['pmex',/\b(?:pmex|commodit\w*|gold|crude|silver|copper|brent|wheat)\b/],
  ['sbp_bill_tenors',/\b(?:t bills?|tbills?|treasury|bills?)\b.*\b(?:tenors?|maturit\w*|cutoff|cut off|isin)\b/],
  ['sbp_bill_auctions',/\b(?:t bills?|tbills?|treasury|bill auctions?|bills)\b/],
  ['sbp_bonds',/\b(?:pibs?|bonds?|coupon)\b/],
  ['sbp_macro_releases',/\b(?:bulletins?|releases?|vintages?|revisions?|issue dates?)\b/],
  ['sbp_macro',/\b(?:macro\w*|econom\w*|policy rate|reserves?|usd|pkr per|exchange rates?|remittances?|broad money|m2|reer|neer|repo rate|current account)\b/],
  ['psx_futures',/\b(?:futures?|open interest|oi contracts?)\b/],
  ['index_summary',/\b(?:concentration|effective members|constituent count|composition|largest weight|how many constituents)\b/],
  ['index_members',/\b(?:members?|membership|constituents?|index weights?|weighting|free float|isin|weights? in|weight of)\b/],
  ['index_levels',/\b(?:index|indices|kse\s*(?:100|30)|kmi\s*30|khistocks|scs|kse100pr|psxdiv20)\b/],
  ['psx_sessions',/\b(?:trading calendar|sessions?|calendar|holidays?|market closed|market open)\b/],
  ['psx_issuer_securities',/\b(?:issuer lookup|company names?|symbol for|ticker for|what ticker|symbol is|listed securities|securities for|issuer securities|which company)\b/],
  ['psx_book_closures',/\b(?:book closures?|register closure)\b/],
  ['psx_meetings',/\b(?:meetings?|agms?|eogm|venue)\b/],
  ['psx_entitlements',/\b(?:entitlements?|ex dates?|ex price dates?)\b/],
  ['psx_announcements',/\b(?:earnings|eps|statements?|profits?|announcements?|financial results?)\b/],
  ['psx_listings',/\b(?:listings?|listed on|listing date|ipos?)\b/],
  ['psx_payouts',/\b(?:payouts?|dividend announcements?)\b/],
  ['psx',/\b(?:psx|shares?|stocks?|close|open|ohlc[v]?|trades?|traded|no trade|openings?|volume|quoted|quotations?|adjusted|holdings?|return|averages?|prices?|dividends?|rsi|macd)\b/]
]
export function detectTable(text, data) {
  const words=norm(text).split(' '), s=norm(text).replaceAll('_',' ')
  const names=Object.keys(data.tables).sort((a,b)=>b.length-a.length)
  const namedByID=words.find(k=>Object.hasOwn(data.tables,k)&&k!=='psx')
  if(namedByID)return namedByID
  const direct=names.find(t=>words.includes(t) && (t.includes('_')||/\b(?:table|file|parquet|in|from|of)\b/.test(s)))
  const named=names.find(t=>t!=='psx'&&s.includes(norm(data.tables[t].title)))
  if(/\b(?:corporate actions?|rights issues?|price observations?|number of (?:quotes|symbols|tickers))\b/.test(s))return direct||'psx'
  const match=tableRules.find(([k,r])=>r.test(s))?.[0]
  if(direct&&direct!=='psx')return direct
  if(named)return named
  if(match && match!=='psx')return match
  for(const word of words.filter(w=>w.includes('_'))){
    const candidates=names.filter(t=>data.tables[t].fields.some(f=>f.column===word))
    if (candidates.length===1)return candidates[0]
  }
  return direct||match
}
const skipCodes = new Set('A I IT US ALL ANY ARE AS AN OR IS AT ON SO TO THE CAN DO IN FOR OF IF WHY WHO SHOW TOP ONE NEXT HOW RUN AND WAS MY NEW DATA PSX KSE PMEX SBP ASK HIGH LOW OPEN CLOSE PRICE MAX MIN MEAN GET DAY AM PM LTD CO MAR JUN JUL MAY AUG APR NOV DEC JAN FEB SEP OCT COMPARE IMAGE_1 AI NO SUM RETURN SOURCE TOTAL BUY SELL PER PREVIOUS SECTOR ASK TIME YEAR MONTH FROM HAS CLOSE USD PKR INDEX LAST AVERAGE FIRST DEFAULT BY LIST TABLES NAME DATE TO GO CODE DAY RATES TAX TURNOVER KIBOR SHOW TICKER VOLUME STOCK RIGHT SECURITIES SERIES VALUE USING BETA SET UNIT BANK LIMITED FULL SELECT ROWS ME DAYS BREAKDOWN SCOPE BOTH EACH COMPARED ANY SIDE THAT WHAT WITH THIS ITS SHARE PRICES YEARLY CHECK PSX'.split(' '))
export function getSymbols(q,d) {
  const known=new Set(d.annual.map(a=>a[0]).concat(d.aliases.map(a=>a[0])))
  const names = d.companies.map(([ticker,n])=>[ticker,norm(n).replace(/\b(limited|ltd|company|inc|plc|the|pakistan limited)\b/g,'').replace(/ +/g,' ').trim()]).filter(([s,n])=>s&&n.length>5 && (' '+norm(q)+' ').includes(' '+n+' ') && known.has(s))
  const words=(q.match(/[a-zA-Z0-9_]+(?:-[a-zA-Z0-9]+)*/g)||[])
  const explicit = q.match(/\b(?:ticker|symbol|exchange code)\s*(?:=|is)?\s*["'$]?([A-Za-z0-9-]+)/i)?.[1]?.toUpperCase()
  const syms=words.filter(w=>!skipCodes.has(w.toUpperCase())||w===explicit||q.includes('$'+w)).map(w=>w.toUpperCase()).filter(w=>known.has(w))
  if(!syms.length)syms.push(...names.map(([s])=>s))
  return uniq(syms)
}
export function fieldNames(text,t) {
  const words = ' '+norm(text)+' ', flat = words.replaceAll('_',' ')
  const candidates=t.fields.filter(f=>words.includes(' '+f.column+' ')||flat.includes(' '+f.column.replaceAll('_',' ')+' ')).map(f=>f.column)
  const syn = [
    ['volume',/\b(?:volume|quantity)\b/],['open',/\bopening(?: price)?s?\b/],['close',/\b(?:closed|closing|closing prices?)\b/],
    ['reference_price',/\breference\b/],['weighted_average',/\bweighted (?:avg|price)/],['earnings_per_share',/\beps\b/],
    ['rsi_14',/\brsi\b/],['average_true_range_14',/\batr\b/],['traded_volume',/\bvolume\b/],
    ['return_1',/\b(?:daily return|price change)\b/],['gross_return',/\bholding return/],['estimated_open',/\bestimated opening/],
    ['close_distribution_adjusted',/\bdistribution adjusted close/],['close_share_adjusted',/\bshare adjusted close/],
    ['close_capital_adjusted',/\bcapital adjusted close/],['index_weight_percent',/\bweights?\b/],
    ['bid_offer_spread',/\bspread\b/],['midpoint',/\b(?:mid|mid point)\b/],['settlement_price',/\bsettlement\b/],
    ['open_interest_contracts',/\bopen interest\b/],['company_name',/\bcompany name\b/]
  ]
  for (const [key,test]of syn) if(test.test(flat)&&t.fields.some(f=>f.column===key))candidates.push(key)
  return uniq(candidates).filter(c=>!candidates.some(b=>b!==c&&('_'+b+'_').includes('_'+c+'_') &&
    !words.replaceAll(' '+b+' ',' ').replaceAll(' '+b.replaceAll('_',' ')+' ',' ').includes(' '+c+' ')))
}

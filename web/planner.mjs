// Only build SELECT statements from the published schema, fixed operations and validated values.
import {dateText} from './parse.mjs'
import {uniq,norm,list,tableRef,fileRef,fieldRef,num,guide} from './search.mjs'
const id = k => {
  if(!/^[a-z][a-z_0-9]*$/.test(k)) throw Error("Unknown field")
  return '"'+k+'"'
}
const str = s => "'"+String(s).replaceAll("'","''")+"'"
const inList = (key,xs) => id(key)+' IN ('+xs.map(str).join(', ')+')'
const numeric = f=>/^(?:DOUBLE|DECIMAL|BIGINT|INTEGER|TINYINT)/.test(f?.type)
const series = [
  [/remittanc/,'REMITTANCES'],[/reer/,'REER'],[/neer/,'NEER'],[/current account/,'CURRENT_ACCOUNT'],
  [/reserve money/,'RESERVE_MONEY'],[/broad money|\bm2\b/,'BROAD_MONEY'],[/policy rate|target rate/,'POLICY_TARGET'],
  [/reverse repo|repo ceiling/,'REVERSE_REPO'],[/repo floor/,'REPO_FLOOR'],
  [/reserves?(?: held)? (?:by )?(?:at )?(?:the )?banks|banks? reserves?/,'RESERVES_BANKS'],
  [/sbp reserves?|reserves? (?:held )?by (?:the )?sbp/,'RESERVES_SBP'],[/reserves?/,'RESERVES_TOTAL'],
  [/usd|pkr|dollar|exchange rate/,'USD_PKR']
]
const defaults = {
  psx_price_limit_schedule:'regime_id from_inclusive to_exclusive up_limit_ratio down_limit_ratio min_rise_pkr min_fall_pkr tick_size_pkr sessions quote_rows rows_with_limits note',
  psx:'symbol trading_date open high low close volume', psx_sessions:'trading_date',
  psx_book_closures:'symbol company_name book_closure_start book_closure_end',
  psx_announcements:'symbol company_name announced_at period_end statement_basis profit_after_tax earnings_per_share',
  psx_issuer_securities:'symbol company_name',psx_entitlements:'symbol company_name ex_price_date entitlement amount unit',
  psx_meetings:'symbol meeting_date meeting_time meeting_type location',psx_listings:'symbol company_name listing_date category',
  psx_payouts:'symbol announcement_time company_name payout sector',
  index_levels:'provider observation_date index_code close turnover',index_members:'snapshot_date index_name symbol index_weight_percent price',
  index_summary:'snapshot_date index_name constituent_count largest_weight_percent top_five_weight_percent',
  kibor:'observation_date tenor_quantity tenor_unit bid offer midpoint bid_offer_spread',
  pmex:'posted_date contract_code quote_id close traded_volume settlement_price',
  psx_futures:'request_date contract_code open_interest_contracts open_interest_volume',
  psx_index_futures:'trading_date contract_code open high low close volume',
  psx_debt:'trading_date symbol category close volume',psx_other_quotes:'trading_date symbol category close volume',
  sbp_bill_auctions:'auction_date auction_number proceeds_pkr_m weighted_average_yield_3_month weighted_average_yield_6_month weighted_average_yield_12_month',
  sbp_bill_tenors:'auction_date term_label cutoff_yield weighted_average_yield',
  sbp_bonds:'auction_date isin tenor_months cutoff_yield weighted_average_yield',
  sbp_macro:'period_start series_id value scale_exponent unit frequency',sbp_macro_releases:'period_start issue_date series_id value previous_value unit scale_exponent'
}
const essential={
  psx_price_limit_schedule:'regime_id from_inclusive to_exclusive',
  psx:'symbol trading_date',index_levels:'provider index_code observation_date',
  index_members:'index_name snapshot_date symbol',index_summary:'index_name snapshot_date',
  kibor:'observation_date tenor_quantity tenor_unit',pmex:'contract_code posted_date quote_id',
  psx_futures:'contract_code request_date',psx_index_futures:'contract_code trading_date',
  sbp_bonds:'auction_date isin tenor_months',sbp_bill_tenors:'auction_date term_label',
  sbp_macro:'period_start series_id unit scale_exponent',sbp_macro_releases:'period_start issue_date series_id unit scale_exponent'
}
const tradeFilter = 'volume > 0'
const complete = 'volume > 0 AND low > 0 AND open BETWEEN low AND high AND close BETWEEN low AND high'
export function sqlPlan({d,t,q,syms,dates,fields,prev,follow,example=false}) {
  const table=t.table, x=norm(q).replaceAll('_',' '), tags=[], filters=[], by=[], cols=new Map(t.fields.map(f=>[f.column,f]))
  const clean = s=>s.replace(/[^A-Z0-9]/g,'')
  const note=[]
  const fail = message=>({title:'Narrow the question',text:message,refs:[tableRef(t)],table})
  const keep = keys=>uniq(keys).filter(c=>cols.has(c))
  const has = test => test.test(x)
  const count=has(/\b(?:how many|count|number of|total rows|total records)\b/)
  const limit=Math.min(50,Math.max(1,+(x.match(/\b(?:show|list|sample|first|top|bottom|last|latest|recent|limit|give me)\s+(\d{1,3})\b/)?.[1]||10)))
  const first=has(/\b(first|earliest|oldest|bottom|beginning)\b/)
  let date=t.coverage_date
  if(table==='psx_entitlements' && has(/\bex dates?\b/))date='ex_price_date'
  if(table==='sbp_macro_releases' && has(/\b(?:released|issued|issue date)\b/))date='issue_date'
  if(!date && dates)return fail('This table has no date field. Look up the issuer or symbol directly.')
  const periods=table==='psx_price_limit_schedule'
  if(periods){
    const requested=x.match(/\b(?:regime|period)(?: id)? (\d{1,2})\b/)
    if(requested) filters.push('regime_id = '+Number(requested[1]))
    note.push('Start dates are included and end dates excluded. Rates are fractions. Check the notes for historical assumptions.')
  }
  if(periods && dates) {
    if(dates.to)filters.push('from_inclusive <= DATE '+str(dates.to))
    if(dates.from)filters.push('to_exclusive > DATE '+str(dates.from))
    tags.push(dateText(dates))
  } else if(date && dates) {
    const expr=/^TIMESTAMP/.test(cols.get(date).type)?'CAST('+id(date)+' AS DATE)':id(date)
    if(dates.from && dates.from===dates.to) filters.push(expr+' = DATE '+str(dates.from))
    else {
      if(dates.from)filters.push(expr+' >= DATE '+str(dates.from))
      if(dates.to)filters.push(expr+' <= DATE '+str(dates.to))
    }
    tags.push(dateText(dates))
  }
  const matches = values=>(q.toUpperCase().match(/\b[A-Z0-9]+(?:-[A-Z0-9]+)*\b/g)||[]).filter(s=>values.includes(s))
  if(table==='psx_debt' || table==='psx_other_quotes') {
    const a=matches(table==='psx_debt'?d.debt:d.other)
    if(a.length)syms=a
  }
  const explicitPrinted = table==='psx' && (has(/\b(?:exchange (?:symbol|code)|as printed|printed ticker)\b/) || syms.some(s=>!d.annual.some(r=>r[0]===s)))
  if(syms.length && cols.has('symbol')){
    const key = explicitPrinted?'exchange_symbol':'symbol'
    filters.push(inList(key,syms))
    tags.push((explicitPrinted?'printed ':'') + list(syms))
    if(explicitPrinted)fields=uniq(['exchange_symbol',...fields])
  }
  if(typeof example==='string'){
    filters.push(id(example)+' IS NOT NULL')
    note.push('Showing examples with a recorded '+example+' value.')
  }
  let tenor
  if(table==='kibor'){
    const m=x.match(/\b(\d{1,2})\s*(weeks?|months?|years?|w|m|y)(?:\b)/)
    if(m)tenor=[+m[1],({w:'week',m:'month',y:'year'})[m[2][0]]]
    else if(follow&&prev.tenor)tenor=prev.tenor
    if(tenor){
      filters.push('tenor_quantity = '+tenor[0]+' AND tenor_unit = '+str(tenor[1]))
      tags.push(tenor.join('-'))
    }
    note.push('Bid, offer and midpoint use the published percentage units.')
  }
  let idx, provider
  if(table.startsWith('index_')) {
    const code=x.replace(/\b(kse|kmi)\s+(\d+)\b/g,'$1$2').toUpperCase()
    idx=d.indices.find(k=>(' '+code+' ').includes(' '+k+' ')) || (/kse all|all shares/.test(x)?'ALLSHR':null)
    if(!idx && follow)idx=prev.idx
    if(idx && table==='index_levels') filters.push('index_code = '+str(idx))
    if(idx && table!=='index_levels'){
      const names=d.members.filter(n=>clean(n.toUpperCase().replace(/ INDEX$/,''))===(idx==='ALLSHR'?'KSEALLSHARES':idx))
      if(!names.length)return fail('That index has no matching constituent report in this collection.')
      filters.push(inList('index_name',names))
    }
    if(idx)tags.push(idx)
    if(table==='index_levels'){
      provider=has(/\bscs\b/)?'SCS':has(/\bkhistocks\b/)?'KHistocks':(follow?prev.provider:null)
      if(provider){filters.push('provider = '+str(provider));tags.push(provider)}
      else note.push('Providers are shown separately. Activity units may differ.')
    }
  }
  let metric
  if(table.startsWith('sbp_macro')){
    const key=series.find(([re])=>re.test(x))?.[1]
    metric=d.metrics.find(m=>q.toUpperCase().includes(m))|| (key && d.metrics.find(m=>m.includes(key))) || (follow?prev.metric:null)
    if(metric){filters.push('series_id = '+str(metric));tags.push(metric)}
    else if(has(/\b(?:inflation|cpi|gdp|unemployment|imports?|exports?|population)\b/))return fail('This economic indicator is outside the 13 series listed in V1. Ask “Which economic series are available?”')
    note.push('Read the unit and scale_exponent with each value. Multiply by 10 to that power for base units.')
  }
  if(cols.has('contract_code')){
    const exact=matches(table==='pmex'?d.pmex:table==='psx_futures'?d.futures:d.contracts)
    const commodity=x.match(/\b(gold|silver|copper|crude|wheat|brent|cotton)\b/)?.[1]?.toUpperCase()
    if(table==='pmex'&&commodity&&!exact.some(k=>k.includes('-'))){
      filters.push('contains(contract_code,'+str(commodity)+')');tags.push(commodity+' codes')
    }else if(exact.length){ filters.push(inList('contract_code',exact));tags.push(list(exact)) }
    else if(table==='psx_futures' && syms.length){
      filters.push('('+syms.map(s=>'starts_with(contract_code, '+str(s+'-')+')').join(' OR ')+')');tags.push(list(syms)+' contracts')
    }
  }
  if(table==='psx') {
    if(has(/\b(?:zero volume|no (?:trades?|trading|volume)|inactive|without (?:a trade|trades|volume))\b/)){
      filters.push('volume = 0');tags.push('zero volume')
    }else if(has(/\bcomplete(?: price)? (?:trade|bar|ohlc|row)/)){
      filters.push(complete);tags.push('complete OHLCV')
    }else if(has(/\b(?:positive volume|traded|active|trades?|trading observations|volume (?:above|over) zero)\b/) || /volume\s*>\s*0\b/i.test(q)){
      filters.push(tradeFilter);tags.push('positive volume')
    }
    if(has(/\b(?:corporate actions?|events?|dividends?|rights issues?|cash distributions?)\b/)){
      filters.push(has(/\b(dividends?|cash distributions?)\b/)?'cash_per_old_share > 0':has(/\brights issues?\b/)?'rights_per_old_share > 0':'event_id IS NOT NULL')
      fields=uniq(['action_class','cash_per_old_share','share_multiplier','rights_per_old_share','subscription_price',...fields])
    }
    if(has(/\b(?:estimated|price|circuit) (?:limit|limits|bounds)\b/))fields=uniq(['reference_price','estimated_lower_limit','estimated_upper_limit',...fields])
    if(has(/\b(?:ohlc[v]?|all prices|price range)\b/))fields=uniq(['open','high','low','close','volume',...fields])
    if(has(/\b(?:adjusted (?:price|close)|adjusted prices)\b/) && !fields.some(f=>f.endsWith('_adjusted')))fields=uniq(['close_share_adjusted','close_capital_adjusted','close_distribution_adjusted','basis_date',...fields])
    if(has(/\b(?:gross return|holding return)\b/))fields=uniq(['previous_traded_date','gross_return','return_sessions',...fields])
    if(fields.some(f=>f.startsWith('estimated_')||f==='early_median_open'))note.push('Estimated values are separate from observations. Opening estimates use end-of-day information.')
    if(fields.includes('close') || !fields.length)note.push('A close with zero volume can be a valuation mark.')
    if(fields.includes('open') && has(/\b(?:archive|reported|estimated|missing|alternative|sources?)\b/))fields=uniq(['open','archive_open','reported_open','estimated_open','early_median_open',...fields])
  }
  if(table==='psx'&&has(/\breturns?\b/)&&!fields.some(f=>f.includes('return'))){
    fields.push('return_1','gross_return','return_sessions')
    note.push('return_1 measures consecutive closes. gross_return uses eligible trade-to-trade intervals. Both are fractions.')
  }
  const op = has(/\b(?:average|avg|mean)\b/)&& !has(/weighted average|average price|true range|moving average|average turnover|average yield/)?'avg':
    has(/\bmedian\b/)&&!has(/\bmedian open/)?'median':has(/\b(?:total|sum|combined)\b/)?'sum':
    has(/\b(?:maximum|max|highest|largest|most|peak|top)\b/)?'max':has(/\b(?:lowest|minimum|min|least|smallest|bottom)\b/)?'min':null
  let measure = fields.find(f=>numeric(cols.get(f))&&!['quote_id','record_id','tenor_quantity','month','weekday','return_sessions'].includes(f))
  if(!measure && op){
    if(table==='kibor')measure='midpoint'
    else if(table.startsWith('sbp_macro'))measure='value'
    else if(table==='index_members')measure='index_weight_percent'
    else if(cols.has('close') && has(/\bprices?\b/))measure='close'
  }
  const missing=has(/\b(?:missing|nulls?|blanks?|unavailable|empty)\b/)
  if(missing && fields.length && !has(/\b(?:including|include)\b/)){
    const target=measure||fields[0];filters.push(id(target)+' IS NULL');tags.push('blank '+target)
  }
  const predicate=q.match(/\b([a-z][\w]*)\s*(>=|<=|>|<|=|above|below|over|under|greater than|less than)\s*(-?\d+(?:\.\d+)?)\b/i)
  if(predicate && numeric(cols.get(predicate[1].toLowerCase()))){
    const f=predicate[1].toLowerCase()
    const operator=({'above':'>','below':'<','over':'>','under':'<','greater than':'>','less than':'<'})[predicate[2].toLowerCase()]||predicate[2]
    filters.push(id(f)+' '+operator+' '+predicate[3]);tags.push(f+' '+operator+' '+predicate[3])
  }
  const groups=[]
  if(table==='index_levels'&&!provider)groups.push('provider')
  if(table==='index_levels'&&!idx)groups.push('index_code')
  if(table==='kibor'&&!tenor)groups.push('tenor_quantity','tenor_unit')
  if(table.startsWith('sbp_macro'))groups.push('series_id','unit','scale_exponent')
  if(table==='pmex')groups.push('contract_code')
  if(syms.length>1 && cols.has('symbol') || cols.has('symbol') && has(/\b(?:per symbol|by (?:symbol|ticker)|for each (?:symbol|ticker))\b/))groups.push('symbol')
  if(table==='index_members'&&!idx)groups.push('index_name')
  if(has(/\b(?:by year|per year|each year|yearly|annually)\b/) && date)by.push('year('+id(date)+') AS "year"')
  else if(has(/\b(?:by month|per month|each month|monthly)\b/) && date)by.push("strftime("+id(date)+", '%Y-%m') AS month")
  const rankedVolume=table==='psx' && measure==='volume' && !count && ['max','min'].includes(op) &&
    !syms.length && has(/\b(?:stocks?|companies|shares?|symbols?|tickers?|securities|traded)\b/) && (!dates || dates.from!==dates.to) && !has(/\b(?:single|one day|day|date)\b/)
  const explicitTop = has(/\b(?:top|bottom|which|when|highest|lowest|largest|most|least|peak|smallest)\b/) && (op==='max'||op==='min')
  const dims=keep((essential[table]||['symbol',date].join(' ')).split(' '))
  let select=[], order=[], grouping='', aggregate=false
  if(rankedVolume){
    aggregate=true
    filters.push('volume > 0')
    select=['symbol', 'CAST(sum(volume) AS VARCHAR) AS total_volume', 'count(*) AS positive_volume_days']
    grouping=' GROUP BY symbol'
    order=['sum(volume) '+(op==='min'?'ASC':'DESC'),'symbol']
    note.push('Ranked by total positive volume per security across the selected period. Rights, funds and preference shares have their own symbols.')
  }else if(count || (op && !explicitTop && measure)) {
    aggregate=true
    if(!count || syms.length>1 || has(/\b(?:by|per|each)\b/))by.push(...uniq(groups).map(id))
    let expression
    if(count) {
      const uniqueKey=has(/\b(?:symbols?|tickers?|companies|issuers?|securities)\b/) && cols.has('symbol')?
        has(/\b(?:companies|issuers)\b/)&&cols.has('company_name')?'company_name':'symbol':
        has(/\b(?:distinct dates|unique dates|different days)\b/)&&date?date:null
      expression=uniqueKey?'count(DISTINCT '+id(uniqueKey)+') AS '+id('distinct_'+uniqueKey):'count(*) AS observations'
    }else{
      if(op==='sum' && /^(?:index_levels|psx_debt|sbp_macro)/.test(table) && !has(/\b(?:volume|free float)\b/))return fail('A sum across unlike instruments or dates would mix units. Pick a single series and ask for its average, minimum or maximum.')
      expression='CAST('+op+'('+id(measure)+') AS VARCHAR) AS '+id(op+'_'+measure)+', count('+id(measure)+') AS values_used'
      if(measure==='close'&&table==='psx'&&!filters.includes(tradeFilter))note.push('The calculation includes every populated close. Ask for traded dates to require positive volume.')
    }
    select=[...by,expression]
    if(by.length) {
      grouping=' GROUP BY '+by.map((_,i)=>i+1).join(', ')
      order=by.map((_,i)=>(i+1)+(first?' ASC':' DESC'))
    }
  }else {
    if(explicitTop&&!measure)return fail('Specify the measure to rank, such as volume, close or index weight.')
    if(op && !measure && !has(/\b(?:weighted average|average price)\b/))return fail('Which measure should I calculate? Try “average close for HBL in 2024”.')
    if(explicitTop && measure) {
      order.push(id(measure)+(op==='min'?' ASC':' DESC')+' NULLS LAST')
      filters.push(id(measure)+' IS NOT NULL');fields.push(measure)
    }
    if(table==='psx'&&fields.some(f=>['close','open','high','low'].includes(f)))fields.push('volume')
    if(!fields.some(f=>!dims.includes(f)) || has(/\b(?:sample|preview)\b/))fields=uniq([...fields,...(defaults[table]||'').split(' ')])
    fields=keep([...dims,...fields])
    select=fields.slice(0,14).map(k=>{
      const type=cols.get(k).type
      return /DATE|TIME|DECIMAL|BIGINT/.test(type)?'CAST('+id(k)+' AS VARCHAR) AS '+id(k):id(k)
    })
    if(date)order.push(id(date)+(first?' ASC':' DESC')+' NULLS LAST')
    const tie=keep(t.key.split(', ')).filter(k=>k!==date)
    order.push(...tie.map(id))
    if(example)order=[]
  }
  const where=filters.length?' WHERE '+filters.join(' AND '):''
  const orderBy=order.length?' ORDER BY '+order.join(', '):''
  let cap = explicitTop&&!has(/\b(?:top|bottom)\s+\d+\b/)?1:limit
  if(!aggregate && !explicitTop && !example && (table==='kibor'&&tenor || table==='sbp_macro'&&metric) && has(/\b(?:latest|first|last|most recent)\b/) && !has(/\b(?:latest|first|last|recent) \d+\b/))cap=1
  if(!aggregate && !explicitTop && !has(/\b(?:show|list|rows?|all|last \d|first \d|latest \d|top \d|recent)\b/) && table==='psx' && syms.length===1 && !dates) cap=1
  if(!aggregate&&table==='psx'&&syms.length>1 && !dates && !explicitTop) {
    grouping=' QUALIFY row_number() OVER (PARTITION BY '+id(explicitPrinted?'exchange_symbol':'symbol')+' ORDER BY trading_date DESC)=1'
    cap=Math.max(cap,syms.length)
  }
  if(!select.length)return fail('Select a field or choose a sample from the directory.')
  if(periods && !aggregate && !explicitTop && !example && !has(/\b(?:first|last|latest|top|recent|limit \d+|show \d+|list \d+)\b/)){
    order=['regime_id']; cap=17
  }
  const sql='SELECT '+select.join(', ')+' FROM read_parquet('+str(table+'.parquet')+')'+where+grouping+orderBy+' LIMIT '+cap
  const pubsql=sql.replace(str(table+'.parquet'),str(t.path))
  const refs=[tableRef(t),fileRef(t)]
  if(measure && cols.has(measure))refs.push(fieldRef(table,measure,cols.get(measure).meaning))
  if(table==='psx')refs.push(guide(1,'Trading dates and prices'))
  const descriptor=tags.join(' · ')||t.title
  return {table, title:descriptor,text:note.join(' '), refs,plan:{sql,pubsql,cap,aggregate,measure,fields},
    details:{table,syms,dates,fields:fields.filter(k=>!dims.includes(k)),tenor,idx,provider,metric},next:
      table==='psx'&&syms.length?['How many traded days for '+list(syms)+'?', 'What is gross_return?']:['List columns in '+table,'How many rows in '+table+'?']}
}

export const PRICE_BOOK = Object.freeze({delegate:Object.freeze({member:350,nonmember:475}),sponsor:Object.freeze({bronze:750,silver:1500,gold:3000})});
export function createOrder(input,id="ORD-DEMO-001"){
 const type=input.purchaseType,qty=Number(input.quantity??1);
 if(!["delegate","sponsor"].includes(type))throw new Error("Unsupported registration type");
 if(!String(input.fullName??"").trim())throw new Error("Full name is required");
 if(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(input.email??"")))throw new Error("A valid email is required");
 let unitPrice,label;
 if(type==="delegate"){
  if(!["member","nonmember"].includes(input.memberType))throw new Error("Choose a membership category");
  if(!Number.isInteger(qty)||qty<1||qty>20)throw new Error("Delegate quantity must be between 1 and 20");
  unitPrice=PRICE_BOOK.delegate[input.memberType];label=input.memberType==="member"?"Member delegate registration":"Non-member delegate registration";
 }else{
  if(!["bronze","silver","gold"].includes(input.sponsorTier))throw new Error("Choose a sponsorship package");
  if(qty!==1)throw new Error("Sponsorship packages are ordered one at a time");
  unitPrice=PRICE_BOOK.sponsor[input.sponsorTier];label=input.sponsorTier[0].toUpperCase()+input.sponsorTier.slice(1)+" sponsorship package";
 }
 return Object.freeze({id,purchaseType:type,label,fullName:String(input.fullName).trim(),email:String(input.email).trim().toLowerCase(),memberType:type==="delegate"?input.memberType:null,memberId:String(input.memberId??"").trim(),sponsorTier:type==="sponsor"?input.sponsorTier:null,company:String(input.company??"").trim(),quantity:qty,unitPrice,total:unitPrice*qty,currency:"USD",status:"pending"});
}
export function applyGatewayEvent(order,event,ledger=[]){
 if(!order||!event?.eventId||!event?.transactionId)throw new Error("Order and gateway event identifiers are required");
 if(ledger.some(x=>x.eventId===event.eventId||x.transactionId===event.transactionId))return{duplicate:true,order,invoice:null,membershipAction:"none",ledger};
 if(event.status!=="paid"){
  const next=Object.freeze({...order,status:event.status==="failed"?"failed":"cancelled"});
  return{duplicate:false,order:next,invoice:null,membershipAction:"none",ledger:[...ledger,Object.freeze({eventId:event.eventId,transactionId:event.transactionId,status:next.status})]};
 }
 const paid=Object.freeze({...order,status:"paid",transactionId:event.transactionId});
 const invoice=Object.freeze({invoiceNumber:"INV-"+order.id,orderId:order.id,transactionId:event.transactionId,customerName:order.fullName,email:order.email,description:order.label,quantity:order.quantity,unitPrice:order.unitPrice,total:order.total,currency:order.currency});
 const action=order.purchaseType==="delegate"&&order.memberType==="member"?"update_pmpro_membership":"record_congress_registration";
 return{duplicate:false,order:paid,invoice,membershipAction:action,ledger:[...ledger,Object.freeze({eventId:event.eventId,transactionId:event.transactionId,status:"paid"})]};
}

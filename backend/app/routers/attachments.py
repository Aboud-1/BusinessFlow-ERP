import base64, binascii, re
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from fastapi.responses import Response
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from ..db import get_db
from ..models import *
from ..schemas import AttachmentIn
from ..deps import require, current_user, client_ip
from ..audit import audit
from ..permissions import has_permission

router = APIRouter(prefix="/attachments", tags=["attachments"])
MAX_BYTES = 3 * 1024 * 1024
MAX_PER_OWNER = 20
OWNERS = {"purchase_invoice": (PurchaseInvoice, "purchases.read", "purchases.create"), "sales_invoice": (SalesInvoice, "sales.read", "sales.create"),
          "payment": (Payment, "payments.read", "payments.create"), "expense": (Expense, "expenses.read", "expenses.create"), "income": (OtherIncome, "income.read", "income.create")}
MAGIC = {"application/pdf": (b"%PDF",), "image/png": (b"\x89PNG\r\n\x1a\n",), "image/jpeg": (b"\xff\xd8\xff",)}

def _meta(a): return {"id": a.id, "owner_type": a.owner_type, "owner_id": a.owner_id, "filename": a.filename, "content_type": a.content_type, "size": a.size, "created_at": a.created_at.isoformat(), "uploaded_by": a.uploaded_by}
def _need(user, owner_type, write):
    perm = OWNERS[owner_type][2 if write else 1]
    if not has_permission(user.role, perm): raise HTTPException(403, "Permission denied")

@router.get("")
def list_attachments(owner_type: str = Query(...), owner_id: int = Query(...), db: Session = Depends(get_db), user: User = Depends(current_user)):
    if owner_type not in OWNERS: raise HTTPException(400, "Unknown owner type")
    _need(user, owner_type, False)
    return [_meta(a) for a in db.scalars(select(Attachment).where(Attachment.owner_type == owner_type, Attachment.owner_id == owner_id).order_by(Attachment.id)).all()]

@router.post("", status_code=201)
def upload(data: AttachmentIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    _need(user, data.owner_type, True)
    if not db.get(OWNERS[data.owner_type][0], data.owner_id): raise HTTPException(404, "Document not found")
    try: raw = base64.b64decode(data.data_base64, validate=True)
    except (binascii.Error, ValueError): raise HTTPException(400, "Invalid file encoding")
    if not raw or len(raw) > MAX_BYTES: raise HTTPException(413, "File must be between 1 byte and 3 MB")
    if not any(raw.startswith(m) for m in MAGIC[data.content_type]): raise HTTPException(400, "File content does not match its declared type")
    if db.scalar(select(func.count(Attachment.id)).where(Attachment.owner_type == data.owner_type, Attachment.owner_id == data.owner_id)) >= MAX_PER_OWNER: raise HTTPException(409, "Too many attachments on this document")
    name = re.sub(r"[^\w.\- ]", "_", data.filename, flags=re.UNICODE)[:255] or "file"
    a = Attachment(owner_type=data.owner_type, owner_id=data.owner_id, filename=name, content_type=data.content_type, size=len(raw), data=raw, uploaded_by=user.id)
    db.add(a); db.flush(); audit(db, user, "attachment.uploaded", data.owner_type, data.owner_id, {"attachment_id": a.id, "filename": name, "size": a.size}, client_ip(request)); db.commit()
    return _meta(a)

@router.get("/{id}/download")
def download(id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    a = db.get(Attachment, id)
    if not a: raise HTTPException(404, "Not found")
    _need(user, a.owner_type, False)
    ascii_name = re.sub(r"[^A-Za-z0-9.\-_ ]", "_", a.filename)
    return Response(a.data, media_type=a.content_type, headers={"Content-Disposition": f'attachment; filename="{ascii_name}"'})

@router.delete("/{id}", status_code=204)
def delete(id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require("attachments.delete"))):
    a = db.get(Attachment, id)
    if not a: raise HTTPException(404, "Not found")
    audit(db, user, "attachment.deleted", a.owner_type, a.owner_id, {"attachment_id": a.id, "filename": a.filename}, client_ip(request)); db.delete(a); db.commit()

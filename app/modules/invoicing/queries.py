"""
Invoicing Domain Database Queries
CRUD operations for EFatura, Odeme, Nakit, Gelir, and related entities.
Uses SQLAlchemy 2.0 style with pagination and filtering.
"""

from typing import Optional, List, Dict, Any, Tuple
from datetime import date, datetime
from decimal import Decimal
from collections import defaultdict
from sqlalchemy import select, func, distinct, and_, or_, update
from sqlalchemy.orm import Session
from app.models import (
    EFatura, B2BEkstre, DigerHarcama, Odeme, OdemeReferans,
    Nakit, POSHareketleri, Gelir, GelirEkstra, EFaturaReferans,
    Kategori, Sube, YemekCeki, Mutabakat, Cari, MuavinDefteri, MuavinEslesmeyenler
)


# ============================================================================
# EFATURA (E-INVOICES) QUERIES
# ============================================================================

def get_efaturalar(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    sube_id: Optional[int] = None,
    kategori_id: Optional[int] = None,
    status: Optional[str] = None,
    donem: Optional[int] = None,
    giden_fatura: Optional[bool] = None,
    search: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    can_view_gizli: bool = False
) -> List[EFatura]:
    """Get e-invoices with optional filtering."""
    stmt = select(EFatura)
    
    if sube_id is not None:
        stmt = stmt.where(EFatura.Sube_ID == sube_id)
    
    if kategori_id is not None:
        stmt = stmt.where(EFatura.Kategori_ID == kategori_id)
    
    # Note: EFatura has no Durum column; status filter removed

    if donem is not None:
        stmt = stmt.where(EFatura.Donem == donem)
        
    if giden_fatura is not None:
        stmt = stmt.where(EFatura.Giden_Fatura == giden_fatura)
        
    if search:
        search_filter = f"%{search}%"
        stmt = stmt.where(
            (EFatura.Fatura_Numarasi.ilike(search_filter)) |
            (EFatura.Alici_Unvani.ilike(search_filter)) |
            (EFatura.Aciklama.ilike(search_filter))
        )

    if end_date is not None:
        stmt = stmt.where(EFatura.Kayit_Tarihi <= end_date)
    
    # Category and Invoice privacy filtering
    if not can_view_gizli:
        from sqlalchemy import or_
        from sqlalchemy.sql.functions import coalesce
        
        # Join with Kategori to check Kategori.Gizli
        # We use an outer join to keep invoices without categories (if any)
        stmt = stmt.outerjoin(Kategori, EFatura.Kategori_ID == Kategori.Kategori_ID)
        
        # Rule: (Kategori.Gizli == 0 OR Kategori.Gizli IS NULL) AND (EFatura.Ozel == 0)
        stmt = stmt.where(
            coalesce(Kategori.Gizli, False) == False,
            EFatura.Ozel == False
        )
    
    stmt = stmt.order_by(EFatura.Donem.desc(), EFatura.Fatura_ID.desc())
    stmt = stmt.offset(skip).limit(limit)
    return db.scalars(stmt).all()


def get_efatura_by_id(db: Session, efatura_id: int) -> Optional[EFatura]:
    """Get e-invoice by ID."""
    return db.get(EFatura, efatura_id)


def get_efatura_by_no(db: Session, fatura_no: str) -> Optional[EFatura]:
    """Get e-invoice by Fatura_Numarasi."""
    stmt = select(EFatura).where(EFatura.Fatura_Numarasi == fatura_no)
    return db.scalars(stmt).first()


def create_efatura(
    db: Session,
    sube_id: int,
    kategori_id: int,
    fatura_no: str,
    fatura_tutari: float,
    kayit_tarihi: Optional[date] = None,
    fatura_tarihi: Optional[date] = None,
    alici_unvani: Optional[str] = "Bölünmüş Fatura Alıcısı",
    donem: Optional[int] = None,
    aciklama: Optional[str] = None,
    ozel: bool = False,
    gunluk: bool = False,
    giden: bool = False
) -> EFatura:
    """Create a new e-invoice with correct field names."""
    if kayit_tarihi is None:
        kayit_tarihi = datetime.now()
    if fatura_tarihi is None:
        fatura_tarihi = date.today()
    
    new_efatura = EFatura(
        Sube_ID=sube_id,
        Kategori_ID=kategori_id,
        Fatura_Numarasi=fatura_no,
        Tutar=fatura_tutari,
        Fatura_Tarihi=fatura_tarihi,
        Alici_Unvani=alici_unvani,
        Donem=donem or 0,
        Aciklama=aciklama,
        Ozel=ozel,
        Gunluk_Harcama=gunluk,
        Giden_Fatura=giden,
        Kayit_Tarihi=kayit_tarihi
    )
    db.add(new_efatura)
    db.commit()
    db.refresh(new_efatura)
    return new_efatura


def update_efatura(
    db: Session,
    efatura_id: int,
    fatura_no: Optional[str] = None,
    fatura_tutari: Optional[float] = None,
    kategori_id: Optional[int] = None,
    donem: Optional[int] = None,
    ozel: Optional[bool] = None,
    gunluk_harcama: Optional[bool] = None,
    aciklama: Optional[str] = None
) -> Optional[EFatura]:
    """Update an e-invoice."""
    efatura = get_efatura_by_id(db, efatura_id)
    if not efatura:
        return None
    
    if fatura_no is not None:
        efatura.Fatura_Numarasi = fatura_no
    if fatura_tutari is not None:
        efatura.Tutar = fatura_tutari
    if kategori_id is not None:
        efatura.Kategori_ID = kategori_id if kategori_id != 0 else None
    if donem is not None:
        efatura.Donem = donem
    if ozel is not None:
        efatura.Ozel = ozel
    if gunluk_harcama is not None:
        efatura.Gunluk_Harcama = gunluk_harcama
    if aciklama is not None:
        efatura.Aciklama = aciklama
    
    db.commit()
    db.refresh(efatura)
    return efatura


def delete_efatura(db: Session, efatura_id: int) -> bool:
    """Delete an e-invoice."""
    efatura = get_efatura_by_id(db, efatura_id)
    if not efatura:
        return False
    
    db.delete(efatura)
    db.commit()
    return True


def create_efatura_bulk(
    db: Session,
    efatura_list: List[dict]
) -> dict:
    """
    Bulk create e-invoices.
    efatura_list should be a list of dicts with EFatura fields.
    Returns counts of added and skipped records.
    """
    added = 0
    skipped = 0
    added_invoices = []
    
    for data in efatura_list:
        try:
            # Check for existing invoice to avoid duplicates
            fatura_no = data.get("Fatura_No")
            if not fatura_no:
                skipped += 1
                continue
                
            existing = db.scalars(
                select(EFatura).where(
                    EFatura.Fatura_Numarasi == fatura_no,
                    EFatura.Sube_ID == data["Sube_ID"]
                )
            ).first()
            if existing:
                skipped += 1
                continue
            
            # Parse date if string
            fatura_tarihi = data.get("Fatura_Tarihi")
            if isinstance(fatura_tarihi, str):
                try:
                    fatura_tarihi = datetime.strptime(fatura_tarihi, "%Y-%m-%d").date()
                except ValueError:
                    fatura_tarihi = datetime.now().date()
            elif not fatura_tarihi:
                fatura_tarihi = datetime.now().date()

            # Business Rules refinement (Reversed)
            is_giden = data.get("Giden_Fatura", False)
            kategori_id = None
            
            if not is_giden:
                # Gelen fatura (Incoming) -> Look up Kategori_ID from EFaturaReferans
                alici_unvani = data.get("Alici_Unvani", "").strip()
                if alici_unvani:
                    ref = db.scalars(
                        select(EFaturaReferans).where(
                            EFaturaReferans.Alici_Unvani == alici_unvani
                        )
                    ).first()
                    if ref:
                        kategori_id = ref.Kategori_ID
            else:
                # Giden fatura (Outgoing) -> Kategori_ID should remain empty (None)
                kategori_id = None

            new_efatura = EFatura(
                Sube_ID=data["Sube_ID"],
                Kategori_ID=kategori_id,
                Fatura_Numarasi=fatura_no,
                Alici_Unvani=data.get("Alici_Unvani", "Bilinmiyor"),
                Alici_VKN_TCKN=data.get("Alici_VKN_TCKN"),
                Tutar=data.get("Fatura_Tutari", 0.0),
                Fatura_Tarihi=fatura_tarihi,
                Donem=data.get("Donem", 0),
                Giden_Fatura=is_giden,
                Ozel=data.get("Ozel", False),
                Gunluk_Harcama=data.get("Gunluk_Harcama", False),
                Aciklama=None,  # User requested this be kept empty
            )
            db.add(new_efatura)
            added += 1
            added_invoices.append(fatura_no)
        except Exception as e:
            db.rollback()
            raise e
            
    db.commit()
    return {"added": added, "skipped": skipped, "added_invoices": added_invoices}


def get_bolunmus_faturalar(db: Session, donem: Optional[int] = None) -> List[dict]:
    """
    Get split invoices (parent-child relationship).
    Parent is identified by category 'Bölünmüş Fatura'.
    Children match 'PARENT_NO-N' naming convention.
    Returns one row per child split, including parent metadata.
    Parents with no children are returned as a single row with NULL child fields.
    """
    from sqlalchemy import text
    
    sql_query = """
    SELECT
        s.Fatura_Numarasi  AS Ana_Fatura,
        s.Tutar            AS Ana_Tutar,
        s.Alici_Unvani     AS Ana_Alici_Unvani,
        s.Fatura_Tarihi    AS Ana_Fatura_Tarihi,
        s.Aciklama         AS Ana_Aciklama,
        s.Donem            AS Ana_Donem,
        s.Gunluk_Harcama   AS Ana_Gunluk,
        s.Sube_ID          AS Ana_Sube_ID,
        t.Fatura_ID,
        t.Fatura_Numarasi,
        t.Alici_Unvani,
        t.Fatura_Tarihi,
        t.Tutar,
        t.Kategori_ID,
        k_t.Kategori_Adi   AS Kategori_Adi,
        t.Aciklama,
        t.Donem,
        t.Ozel,
        t.Gunluk_Harcama,
        t.Sube_ID
    FROM e_Fatura s
    INNER JOIN Kategori k
        ON s.Kategori_ID = k.Kategori_ID
        AND k.Kategori_ID = 88
    LEFT JOIN e_Fatura t
        ON t.Fatura_Numarasi LIKE CONCAT(s.Fatura_Numarasi, '-%')
        AND t.Fatura_Numarasi != s.Fatura_Numarasi
    LEFT JOIN Kategori k_t ON t.Kategori_ID = k_t.Kategori_ID
    """
    
    if donem:
        sql_query += f" WHERE s.Donem = {donem}"
        
    sql_query += " ORDER BY s.Fatura_Numarasi, t.Fatura_Numarasi;"
    
    result = db.execute(text(sql_query))
    rows = []
    for row in result:
        rows.append(row._asdict())
    return rows



# ============================================================================
# B2B EKSTRE (B2B STATEMENTS) QUERIES
# ============================================================================

def create_b2b_ekstre_bulk(
    db: Session,
    ekstre_list: List[dict]
) -> dict:
    """
    Bulk create B2B ekstre records with optimized batch processing.
    """
    added = 0
    skipped = 0
    added_indices = []
    
    if not ekstre_list:
        return {"added": 0, "skipped": 0, "added_indices": []}

    # Preparation: Collect keys for batch lookups
    all_sube_ids = set()
    all_fis_nos = set()
    all_fatura_nos = set()
    processed_rows = []

    for data in ekstre_list:
        sube_id = data.get("Sube_ID")
        if not sube_id: continue
        all_sube_ids.add(sube_id)

        # Parse and normalize Date
        tarih_val = data.get("Tarih")
        if isinstance(tarih_val, str):
            try:
                tarih = datetime.strptime(tarih_val, "%Y-%m-%d").date()
            except ValueError:
                tarih = datetime.now().date()
        elif isinstance(tarih_val, (date, datetime)):
            tarih = tarih_val if isinstance(tarih_val, date) else tarih_val.date()
        else:
            tarih = datetime.now().date()

        fis_no = (data.get("Fis_No") or "").strip()
        fatura_no = (data.get("Fatura_No") or "").strip()
        
        all_fis_nos.add(fis_no)
        if fatura_no: all_fatura_nos.add(fatura_no)
        
        # Store for second pass
        processed_rows.append({
            "index": data.get("_index"),
            "data": data,
            "tarih": tarih,
            "fis_no": fis_no,
            "fatura_no": fatura_no,
            "sube_id": sube_id,
            "borc": float(data.get("Borc", 0.0)),
            "alacak": float(data.get("Alacak", 0.0))
        })

    if not processed_rows:
        return {"added": 0, "skipped": 0}

    # Batch Fetch 1: Existing B2BEkstre for duplicate check
    # We fetch all matching Fis_No for the involved branches
    existing_stmt = select(B2BEkstre).where(
        B2BEkstre.Sube_ID.in_(list(all_sube_ids)),
        B2BEkstre.Fis_No.in_(list(all_fis_nos))
    )
    existing_ekstreler = db.scalars(existing_stmt).all()
    # Lookup map: (Fis_No, Tarih, Sube_ID, Borc, Alacak) -> Record
    ekstre_map = {
        (e.Fis_No, e.Tarih, e.Sube_ID, float(e.Borc), float(e.Alacak)): e 
        for e in existing_ekstreler
    }

    # Batch Fetch 2: Relevant EFaturalar for description updates
    # Combine Fatura_No and Fis_No as they are both used for matching
    invoice_match_candidates = all_fatura_nos.union(all_fis_nos)
    efatura_stmt = select(EFatura).where(
        EFatura.Sube_ID.in_(list(all_sube_ids)),
        EFatura.Fatura_Numarasi.in_(list(invoice_match_candidates))
    )
    existing_efaturalar = db.scalars(efatura_stmt).all()
    # Lookup map: (Fatura_Numarasi, Sube_ID) -> Record
    efatura_map = {
        (f.Fatura_Numarasi, f.Sube_ID): f 
        for f in existing_efaturalar
    }

    # Processing Loop
    for item in processed_rows:
        data = item["data"]
        tarih = item["tarih"]
        fis_no = item["fis_no"]
        fatura_no = item["fatura_no"]
        sube_id = item["sube_id"]
        borc = item["borc"]
        alacak = item["alacak"]

        # 1. EFatura description update logic
        match_invoice_no = fatura_no or fis_no
        aciklama_from_b2b = data.get("Aciklama")
        
        if match_invoice_no and aciklama_from_b2b:
            ef = efatura_map.get((match_invoice_no, sube_id))
            if ef and not ef.Aciklama:
                ef.Aciklama = aciklama_from_b2b

        # 2. Duplicate Check
        if (fis_no, tarih, sube_id, borc, alacak) in ekstre_map:
            skipped += 1
            continue

        # 3. Create new record
        donem = int(str(tarih.year)[-2:] + str(tarih.month).zfill(2))
        
        new_ekstre = B2BEkstre(
            Tarih=tarih,
            Fis_No=fis_no,
            Fis_Turu=data.get("Fis_Turu"),
            Aciklama=data.get("Aciklama"),
            Borc=borc,
            Alacak=alacak,
            Toplam_Bakiye=data.get("Toplam_Bakiye", 0.0),
            Fatura_No=fatura_no,
            Fatura_Metni=data.get("Fatura_Metni"),
            Donem=donem,
            Sube_ID=sube_id,
        )
        db.add(new_ekstre)
        # Update map to prevent duplicates within the same file too
        ekstre_map[(fis_no, tarih, sube_id, borc, alacak)] = new_ekstre
        added += 1
        if item.get("index") is not None:
            added_indices.append(item["index"])

    try:
        db.commit()
    except Exception as e:
        db.rollback()
        raise e

    return {"added": added, "skipped": skipped, "added_indices": added_indices}


# ============================================================================
# ODEME (PAYMENTS) QUERIES
# ============================================================================

def get_odemeler(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    sube_id: Optional[int] = None,
    kategori_id: Optional[int] = None,
    status: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
) -> List[Odeme]:
    """Get payments with optional filtering."""
    stmt = select(Odeme)
    
    if sube_id is not None:
        stmt = stmt.where(Odeme.Sube_ID == sube_id)
    
    if kategori_id is not None:
        stmt = stmt.where(Odeme.Kategori_ID == kategori_id)
    
    if status is not None:
        stmt = stmt.where(Odeme.Durum == status)
    
    if start_date is not None:
        stmt = stmt.where(Odeme.Odeme_Tarihi >= start_date)
    
    if end_date is not None:
        stmt = stmt.where(Odeme.Odeme_Tarihi <= end_date)
    
    stmt = stmt.offset(skip).limit(limit)
    return db.scalars(stmt).all()


def get_odeme_by_id(db: Session, odeme_id: int) -> Optional[Odeme]:
    """Get payment by ID."""
    return db.get(Odeme, odeme_id)


def create_odeme(
    db: Session,
    sube_id: int,
    kategori_id: int,
    odeme_tutari: float,
    odeme_tarihi: Optional[date] = None,
    odeme_sekli: str = "Nakit",
    aciklama: Optional[str] = None
) -> Odeme:
    """Create a new payment."""
    if odeme_tarihi is None:
        odeme_tarihi = datetime.now().date()
    
    new_odeme = Odeme(
        Sube_ID=sube_id,
        Kategori_ID=kategori_id,
        Odeme_Tutari=odeme_tutari,
        Odeme_Tarihi=odeme_tarihi,
        Odeme_Sekli=odeme_sekli,
        Aciklama=aciklama,
        Durum='Tamamlandı'
    )
    db.add(new_odeme)
    db.commit()
    db.refresh(new_odeme)
    return new_odeme


def update_odeme(
    db: Session,
    odeme_id: int,
    odeme_tutari: Optional[float] = None,
    odeme_sekli: Optional[str] = None,
    durum: Optional[str] = None,
    aciklama: Optional[str] = None
) -> Optional[Odeme]:
    """Update a payment."""
    odeme = get_odeme_by_id(db, odeme_id)
    if not odeme:
        return None
    
    if odeme_tutari is not None:
        odeme.Odeme_Tutari = odeme_tutari
    if odeme_sekli is not None:
        odeme.Odeme_Sekli = odeme_sekli
    if durum is not None:
        odeme.Durum = durum
    if aciklama is not None:
        odeme.Aciklama = aciklama
    
    db.commit()
    db.refresh(odeme)
    return odeme


def delete_odeme(db: Session, odeme_id: int) -> bool:
    """Delete a payment."""
    odeme = get_odeme_by_id(db, odeme_id)
    if not odeme:
        return False
    
    db.delete(odeme)
    db.commit()
    return True

def create_odeme_bulk(
    db: Session,
    odeme_list: List[dict]
) -> dict:
    """
    Bulk create Odeme records.
    Returns counts of added and skipped records, and indices of added items.
    """
    added = 0
    skipped = 0
    added_indices = []
    
    # Pre-fetch all OdemeReferans to match Kategori_ID
    odeme_referanslar = db.execute(select(OdemeReferans)).scalars().all()
    
    for data in odeme_list:
        try:
            # Parse date if string
            tarih = data.get("Odeme_Tarihi")
            if isinstance(tarih, str):
                try:
                    tarih = datetime.strptime(tarih, "%Y-%m-%d").date()
                except ValueError:
                    tarih = datetime.now().date()
            elif not tarih:
                tarih = datetime.now().date()
            
            # Allow duplicates? GumusBulut Odeme typically allows multiple identical records but maybe we check exact matches to prevent accidental double-submit
            aciklama = data.get("Aciklama", "")
            
            existing = db.scalars(
                select(Odeme).where(
                    Odeme.Sube_ID == data["Sube_ID"],
                    Odeme.Tarih == tarih,
                    Odeme.Tutar == data.get("Odeme_Tutari", 0.0),
                    Odeme.Aciklama == aciklama
                )
            ).first()
            
            if existing:
                skipped += 1
                continue
            
            # Find Kategori_ID from odeme_referanslar
            kategori_id = None
            if aciklama:
                for ref in odeme_referanslar:
                    if ref.Referans_Metin and ref.Referans_Metin in aciklama:
                        kategori_id = ref.Kategori_ID
                        break
                
            new_odeme = Odeme(
                Sube_ID=data["Sube_ID"],
                Tip=data.get("Tip", ""),
                Hesap_Adi=data.get("Hesap_Adi", ""),
                Tarih=tarih,
                Aciklama=aciklama,
                Tutar=data.get("Odeme_Tutari", 0.0),
                Kategori_ID=kategori_id, # Assigned from referanslar
                Donem=data.get("Donem")
            )
            db.add(new_odeme)
            added += 1
            if data.get("_index") is not None:
                added_indices.append(data["_index"])
        except Exception as e:
            db.rollback()
            raise e
            
    db.commit()
    return {"added": added, "skipped": skipped, "added_indices": added_indices}


# ============================================================================
# NAKIT (CASH) QUERIES
# ============================================================================

def get_nakit_list(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    sube_id: Optional[int] = None,
    kategori_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
) -> List[Nakit]:
    """Get cash transactions with optional filtering."""
    stmt = select(Nakit)
    
    if sube_id is not None:
        stmt = stmt.where(Nakit.Sube_ID == sube_id)
    
    if kategori_id is not None:
        stmt = stmt.where(Nakit.Kategori_ID == kategori_id)
    
    if start_date is not None:
        stmt = stmt.where(Nakit.Islem_Tarihi >= start_date)
    
    if end_date is not None:
        stmt = stmt.where(Nakit.Islem_Tarihi <= end_date)
    
    stmt = stmt.offset(skip).limit(limit)
    return db.scalars(stmt).all()


def get_nakit_by_id(db: Session, nakit_id: int) -> Optional[Nakit]:
    """Get cash transaction by ID."""
    return db.get(Nakit, nakit_id)


def create_nakit(
    db: Session,
    sube_id: int,
    kategori_id: int,
    islem_tutari: float,
    islem_sekli: str,
    islem_tarihi: Optional[date] = None,
    aciklama: Optional[str] = None
) -> Nakit:
    """Create a new cash transaction."""
    if islem_tarihi is None:
        islem_tarihi = datetime.now().date()
    
    new_nakit = Nakit(
        Sube_ID=sube_id,
        Kategori_ID=kategori_id,
        Islem_Tutari=islem_tutari,
        Islem_Sekli=islem_sekli,
        Islem_Tarihi=islem_tarihi,
        Aciklama=aciklama
    )
    db.add(new_nakit)
    db.commit()
    db.refresh(new_nakit)
    return new_nakit


def update_nakit(
    db: Session,
    nakit_id: int,
    islem_tutari: Optional[float] = None,
    islem_sekli: Optional[str] = None,
    aciklama: Optional[str] = None
) -> Optional[Nakit]:
    """Update a cash transaction."""
    nakit = get_nakit_by_id(db, nakit_id)
    if not nakit:
        return None
    
    if islem_tutari is not None:
        nakit.Islem_Tutari = islem_tutari
    if islem_sekli is not None:
        nakit.Islem_Sekli = islem_sekli
    if aciklama is not None:
        nakit.Aciklama = aciklama
    
    db.commit()
    db.refresh(nakit)
    return nakit


def delete_nakit(db: Session, nakit_id: int) -> bool:
    """Delete a cash transaction."""
    nakit = get_nakit_by_id(db, nakit_id)
    if not nakit:
        return False
    
    db.delete(nakit)
    db.commit()
    return True


# ============================================================================
# GELIR (INCOME) QUERIES
# ============================================================================

def get_gelirler(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    sube_id: Optional[int] = None,
    kategori_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
) -> List[Gelir]:
    """Get incomes with optional filtering."""
    stmt = select(Gelir)
    
    if sube_id is not None:
        stmt = stmt.where(Gelir.Sube_ID == sube_id)
    
    if kategori_id is not None:
        stmt = stmt.where(Gelir.Kategori_ID == kategori_id)
    
    if start_date is not None:
        stmt = stmt.where(Gelir.Kayit_Tarihi >= start_date)
    
    if end_date is not None:
        stmt = stmt.where(Gelir.Kayit_Tarihi <= end_date)
    
    stmt = stmt.offset(skip).limit(limit)
    stmt = stmt.offset(skip).limit(limit)
    return db.scalars(stmt).all()


# ============================================================================
# ODEME (PAYMENT) QUERIES
# ============================================================================

def get_odemeler(
    db: Session,
    sube_id: Optional[int] = None,
    donem: Optional[int] = None,
    kategori_id: Optional[int] = None,
    search_term: Optional[str] = None,
    sadece_kategorisiz: bool = False,
    skip: int = 0,
    limit: int = 5000
) -> List[Odeme]:
    """Get payments with exact filtering matching the legacy UI constraints."""
    from sqlalchemy import select, or_, cast, String
    
    stmt = select(Odeme)
    
    if sube_id is not None:
        stmt = stmt.where(Odeme.Sube_ID == sube_id)
        
    if donem is not None:
        stmt = stmt.where(Odeme.Donem == donem)
        
    if sadece_kategorisiz:
        stmt = stmt.where(Odeme.Kategori_ID.is_(None))
    elif kategori_id is not None:
        stmt = stmt.where(Odeme.Kategori_ID == kategori_id)
        
    if search_term:
        term = f"%{search_term}%"
        stmt = stmt.where(
            or_(
                Odeme.Tip.ilike(term),
                Odeme.Hesap_Adi.ilike(term),
                Odeme.Aciklama.ilike(term),
                cast(Odeme.Tutar, String).ilike(term)
            )
        )
        
    stmt = stmt.order_by(Odeme.Tarih.desc()).offset(skip).limit(limit)
    return db.scalars(stmt).all()

def update_odeme(
    db: Session,
    odeme_id: int,
    kategori_id: Optional[int] = None,
    donem: Optional[int] = None,
    kategori_clear: bool = False,
    donem_clear: bool = False
) -> Optional[Odeme]:
    """Update payment category or period fields inline."""
    odeme = db.get(Odeme, odeme_id)
    if not odeme:
        return None
        
    if kategori_clear:
        odeme.Kategori_ID = None
    elif kategori_id is not None:
        odeme.Kategori_ID = kategori_id
        
    if donem_clear:
        odeme.Donem = None
    elif donem is not None:
        odeme.Donem = donem
        
    db.commit()
    db.refresh(odeme)
    return odeme


def get_gelir_by_id(db: Session, gelir_id: int) -> Optional[Gelir]:
    """Get income by ID."""
    return db.get(Gelir, gelir_id)


def create_gelir(
    db: Session,
    sube_id: int,
    kategori_id: int,
    gelir_tutari: float,
    kayit_tarihi: Optional[date] = None,
    aciklama: Optional[str] = None
) -> Gelir:
    """Create a new income."""
    if kayit_tarihi is None:
        kayit_tarihi = datetime.now().date()
    
    new_gelir = Gelir(
        Sube_ID=sube_id,
        Kategori_ID=kategori_id,
        Gelir_Tutari=gelir_tutari,
        Kayit_Tarihi=kayit_tarihi,
        Aciklama=aciklama
    )
    db.add(new_gelir)
    db.commit()
    db.refresh(new_gelir)
    return new_gelir


def update_gelir(
    db: Session,
    gelir_id: int,
    gelir_tutari: Optional[float] = None,
    aciklama: Optional[str] = None
) -> Optional[Gelir]:
    """Update income."""
    gelir = get_gelir_by_id(db, gelir_id)
    if not gelir:
        return None
    
    if gelir_tutari is not None:
        gelir.Gelir_Tutari = gelir_tutari
    if aciklama is not None:
        gelir.Aciklama = aciklama
    
    db.commit()
    db.refresh(gelir)
    return gelir


def delete_gelir(db: Session, gelir_id: int) -> bool:
    """Delete income."""
    gelir = get_gelir_by_id(db, gelir_id)
    if not gelir:
        return False
    
    db.delete(gelir)
    db.commit()
    return True


# ============================================================================
# DIGER HARCAMA (OTHER EXPENSES) QUERIES
# ============================================================================

def get_diger_harcamalar(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    sube_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
) -> List[DigerHarcama]:
    """Get other expenses with optional filtering."""
    stmt = select(DigerHarcama)
    
    if sube_id is not None:
        stmt = stmt.where(DigerHarcama.Sube_ID == sube_id)
    
    if start_date is not None:
        stmt = stmt.where(DigerHarcama.Kayit_Tarihi >= start_date)
    
    if end_date is not None:
        stmt = stmt.where(DigerHarcama.Kayit_Tarihi <= end_date)
    
    stmt = stmt.offset(skip).limit(limit)
    return db.scalars(stmt).all()


def get_diger_harcama_by_id(db: Session, harcama_id: int) -> Optional[DigerHarcama]:
    """Get other expense by ID."""
    return db.get(DigerHarcama, harcama_id)


def create_diger_harcama(
    db: Session,
    sube_id: int,
    harcama_adi: str,
    harcama_tutari: float,
    kayit_tarihi: Optional[date] = None,
    aciklama: Optional[str] = None
) -> DigerHarcama:
    """Create a new other expense."""
    if kayit_tarihi is None:
        kayit_tarihi = datetime.now().date()
    
    new_harcama = DigerHarcama(
        Sube_ID=sube_id,
        Harcama_Adi=harcama_adi,
        Harcama_Tutari=harcama_tutari,
        Kayit_Tarihi=kayit_tarihi,
        Aciklama=aciklama
    )
    db.add(new_harcama)
    db.commit()
    db.refresh(new_harcama)
    return new_harcama


def update_diger_harcama(
    db: Session,
    harcama_id: int,
    harcama_adi: Optional[str] = None,
    harcama_tutari: Optional[float] = None,
    aciklama: Optional[str] = None
) -> Optional[DigerHarcama]:
    """Update other expense."""
    harcama = get_diger_harcama_by_id(db, harcama_id, can_view_gizli=True)
    if not harcama:
        return None
    
    if harcama_adi is not None:
        harcama.Harcama_Adi = harcama_adi
    if harcama_tutari is not None:
        harcama.Harcama_Tutari = harcama_tutari
    if aciklama is not None:
        harcama.Aciklama = aciklama
    
    db.commit()
    db.refresh(harcama)
    return harcama


def delete_diger_harcama(db: Session, harcama_id: int) -> bool:
    """Delete other expense."""
    harcama = get_diger_harcama_by_id(db, harcama_id, can_view_gizli=True)
    if not harcama:
        return False
    
    db.delete(harcama)
    db.commit()
    return True


# ============================================================================
# POSHAREKETLERİ (POS TRANSACTIONS) QUERIES
# ============================================================================

def get_pos_hareketleri(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    sube_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
) -> List[POSHareketleri]:
    """Get POS transactions with optional filtering."""
    stmt = select(POSHareketleri)
    
    if sube_id is not None:
        stmt = stmt.where(POSHareketleri.Sube_ID == sube_id)
    
    if start_date is not None:
        stmt = stmt.where(POSHareketleri.Islem_Tarihi >= start_date)
    
    if end_date is not None:
        stmt = stmt.where(POSHareketleri.Islem_Tarihi <= end_date)
    
    stmt = stmt.offset(skip).limit(limit)
    return db.scalars(stmt).all()


def get_pos_hareketi_by_id(db: Session, hareketi_id: int) -> Optional[POSHareketleri]:
    """Get POS transaction by ID."""
    return db.get(POSHareketleri, hareketi_id)


def create_pos_hareketi(
    db: Session,
    sube_id: int,
    islem_tutari: float,
    pos_adi: str,
    islem_tarihi: Optional[date] = None,
    aciklama: Optional[str] = None
) -> POSHareketleri:
    """Create a new POS transaction."""
    if islem_tarihi is None:
        islem_tarihi = datetime.now().date()
    
    new_hareketi = POSHareketleri(
        Sube_ID=sube_id,
        Islem_Tutari=islem_tutari,
        Pos_Adi=pos_adi,
        Islem_Tarihi=islem_tarihi,
        Aciklama=aciklama
    )
    db.add(new_hareketi)
    db.commit()
    db.refresh(new_hareketi)
    return new_hareketi


def update_pos_hareketi(
    db: Session,
    hareketi_id: int,
    islem_tutari: Optional[float] = None,
    pos_adi: Optional[str] = None,
    aciklama: Optional[str] = None
) -> Optional[POSHareketleri]:
    """Update POS transaction."""
    hareketi = get_pos_hareketi_by_id(db, hareketi_id)
    if not hareketi:
        return None
    
    if islem_tutari is not None:
        hareketi.Islem_Tutari = islem_tutari
    if pos_adi is not None:
        hareketi.Pos_Adi = pos_adi
    if aciklama is not None:
        hareketi.Aciklama = aciklama
    
    db.commit()
    db.refresh(hareketi)
    return hareketi


def delete_pos_hareketi(db: Session, hareketi_id: int) -> bool:
    """Delete POS transaction."""
    hareketi = get_pos_hareketi_by_id(db, hareketi_id)
    if not hareketi:
        return False
    
    db.delete(hareketi)
    db.commit()
    return True


def create_pos_hareketi_bulk(
    db: Session,
    pos_list: List[dict]
) -> dict:
    """
    Bulk create POS transactions.
    pos_list should be a list of dicts with POSHareketleri fields.
    Returns counts of added and skipped records, plus added_indices.
    """
    added = 0
    skipped = 0
    added_indices = []
    
    for data in pos_list:
        try:
            # Check for existing transaction to avoid duplicates
            # Using Islem_Tarihi, Islem_Tutari, and Sube_ID as a unique-ish combination
            islem_tarihi = data.get("Islem_Tarihi")
            if isinstance(islem_tarihi, str):
                try:
                    islem_tarihi = datetime.strptime(islem_tarihi, "%Y-%m-%d").date()
                except ValueError:
                    islem_tarihi = None
            
            if not islem_tarihi:
                skipped += 1
                continue

            existing = db.scalars(
                select(POSHareketleri).where(
                    POSHareketleri.Islem_Tarihi == islem_tarihi,
                    POSHareketleri.Islem_Tutari == data["Islem_Tutari"],
                    POSHareketleri.Sube_ID == data["Sube_ID"]
                )
            ).first()
            
            if existing:
                skipped += 1
                continue
            
            # Parse Hesaba_Gecis if string
            hesaba_gecis = data.get("Hesaba_Gecis")
            if isinstance(hesaba_gecis, str):
                try:
                    hesaba_gecis = datetime.strptime(hesaba_gecis, "%Y-%m-%d").date()
                except ValueError:
                    hesaba_gecis = islem_tarihi # Fallback
            elif not hesaba_gecis:
                hesaba_gecis = islem_tarihi

            new_hareketi = POSHareketleri(
                Islem_Tarihi=islem_tarihi,
                Hesaba_Gecis=hesaba_gecis,
                Para_Birimi=data.get("Para_Birimi", "TRY"),
                Islem_Tutari=data["Islem_Tutari"],
                Kesinti_Tutari=data.get("Kesinti_Tutari", 0.00),
                Net_Tutar=data.get("Net_Tutar"),
                Sube_ID=data["Sube_ID"]
            )
            db.add(new_hareketi)
            added += 1
            if data.get("_index") is not None:
                added_indices.append(data["_index"])
            
        except Exception as e:
            print(f"Error skipping POS row: {e}")
            skipped += 1
            continue
            
    db.commit()
    return {"added": added, "skipped": skipped, "added_indices": added_indices}

# ============================================================================
# DIGER HARCAMA (OTHER EXPENSES) QUERIES
# ============================================================================

def get_diger_harcamalar(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    sube_id: Optional[int] = None,
    donem: Optional[int] = None,
    kategori_id: Optional[int] = None,
    harcama_tipi: Optional[str] = None,
    can_view_gizli: bool = False
) -> List[DigerHarcama]:
    """Get Diger Harcamalar with optional filtering."""
    stmt = select(DigerHarcama)
    
    if not can_view_gizli:
        stmt = stmt.join(Kategori).where(Kategori.Gizli == False)
    
    if sube_id is not None:
        stmt = stmt.where(DigerHarcama.Sube_ID == sube_id)
    if donem is not None:
        stmt = stmt.where(DigerHarcama.Donem == donem)
    if kategori_id is not None:
        stmt = stmt.where(DigerHarcama.Kategori_ID == kategori_id)
    if harcama_tipi:
        stmt = stmt.where(DigerHarcama.Harcama_Tipi == harcama_tipi)
    
    stmt = stmt.offset(skip).limit(limit)
    return db.scalars(stmt).all()

def get_diger_harcama_by_id(db: Session, harcama_id: int, can_view_gizli: bool = False) -> Optional[DigerHarcama]:
    """Get a single Diger Harcama by ID with visibility check."""
    stmt = select(DigerHarcama).where(DigerHarcama.Harcama_ID == harcama_id)
    if not can_view_gizli:
        # Join with Kategori to check Gizli status
        stmt = stmt.join(Kategori).where(Kategori.Gizli == False)
    
    return db.scalars(stmt).first()

def create_diger_harcama(
    db: Session,
    data: dict,
    imaj: Optional[bytes] = None,
    imaj_adi: Optional[str] = None
) -> DigerHarcama:
    """Create a new Diger Harcama record."""
    new_harcama = DigerHarcama(
        Alici_Adi=data.get('Alici_Adi'),
        Belge_Numarasi=data.get('Belge_Numarasi'),
        Belge_Tarihi=data.get('Belge_Tarihi'),
        Donem=data.get('Donem'),
        Tutar=data.get('Tutar'),
        Kategori_ID=data.get('Kategori_ID'),
        Harcama_Tipi=data.get('Harcama_Tipi'),
        Gunluk_Harcama=data.get('Gunluk_Harcama', False),
        Sube_ID=data.get('Sube_ID'),
        Açıklama=data.get('Açıklama'),
        Imaj=imaj,
        Imaj_Adi=imaj_adi
    )
    db.add(new_harcama)
    db.commit()
    db.refresh(new_harcama)
    return new_harcama

def update_diger_harcama(
    db: Session,
    harcama_id: int,
    data: dict,
    imaj: Optional[bytes] = None,
    imaj_adi: Optional[str] = None,
    clear_image: bool = False
) -> Optional[DigerHarcama]:
    """Update a Diger Harcama record."""
    harcama = get_diger_harcama_by_id(db, harcama_id, can_view_gizli=True)
    if not harcama:
        return None
        
    for key, value in data.items():
        if hasattr(harcama, key) and value is not None:
            setattr(harcama, key, value)
            
    if clear_image:
        harcama.Imaj = None
        harcama.Imaj_Adi = None
    elif imaj is not None:
        harcama.Imaj = imaj
        harcama.Imaj_Adi = imaj_adi
        
    db.commit()
    db.refresh(harcama)
    return harcama

def delete_diger_harcama(db: Session, harcama_id: int) -> bool:
    """Delete a Diger Harcama record."""
    harcama = get_diger_harcama_by_id(db, harcama_id, can_view_gizli=True)
    if not harcama:
        return False
        
    db.delete(harcama)
    db.commit()
    return True


def get_diger_harcama_defaults(db: Session) -> List[Any]:
    """Get all default other expenses templates."""
    from app.models.models import DigerHarcamaDefault
    stmt = select(DigerHarcamaDefault).order_by(DigerHarcamaDefault.Harcama_Default_ID.asc())
    return db.scalars(stmt).all()


def bulk_create_diger_harcama(db: Session, records: List[dict]) -> List[DigerHarcama]:
    """Bulk create Diger Harcama records in a single transaction."""
    from app.models.models import DigerHarcama
    created = []
    try:
        for r in records:
            item = DigerHarcama(
                Alici_Adi=r["Alici_Adi"],
                Belge_Numarasi=r.get("Belge_Numarasi"),
                Belge_Tarihi=r["Belge_Tarihi"],
                Donem=r["Donem"],
                Tutar=r["Tutar"],
                Kategori_ID=r["Kategori_ID"],
                Harcama_Tipi=r["Harcama_Tipi"],
                Gunluk_Harcama=r.get("Gunluk_Harcama", False),
                Sube_ID=r["Sube_ID"],
                Açıklama=r.get("Açıklama"),
                Imaj=None,
                Imaj_Adi=None
            )
            db.add(item)
            created.append(item)
        db.commit()
        return created
    except Exception as e:
        db.rollback()
        raise e


def get_efatura_by_harcama_id(db: Session, harcama_id: int) -> Optional[EFatura]:
    """Find the e-invoice linked to this Harcama ID via description."""
    search_str = f"Diğer Harcama - {harcama_id}"
    stmt = select(EFatura).where(EFatura.Aciklama == search_str)
    return db.scalars(stmt).first()

# ============================================================================
# GELIR EKSTRA (REVENUE EXTRA) QUERIES
# ============================================================================

def update_tabak_sayisi_bulk(db: Session, sube_id: int, data_list: List[dict]) -> dict:
    """
    Update Tabak_Sayisi in GelirEkstra for multiple dates.
    If record doesn't exist, it might be skipped or created with default values.
    Traditional GümüşBulut behavior is to update existing records.
    """
    updated_count = 0
    not_found_count = 0
    updated_indices = []
    errors = []

    for index, item in enumerate(data_list):
        try:
            islem_tarihi = item.get('islem_tarihi')
            tabak_sayisi = item.get('tabak_sayisi')

            if not islem_tarihi:
                continue

            # Convert to date object if it's a string
            if isinstance(islem_tarihi, str):
                islem_tarihi = datetime.strptime(islem_tarihi, '%Y-%m-%d').date()

            # Search for existing record
            stmt = select(GelirEkstra).where(
                GelirEkstra.Sube_ID == sube_id,
                GelirEkstra.Tarih == islem_tarihi
            )
            record = db.scalars(stmt).first()

            if record:
                record.Tabak_Sayisi = int(tabak_sayisi)
                updated_count += 1
                if item.get('_index') is not None:
                    updated_indices.append(item['_index'])
            else:
                # In SilverCloud, if record doesn't exist, we skip it
                # as GelirEkstra records are usually created by robotpos daily sync.
                not_found_count += 1
                
        except Exception as e:
            errors.append(f"Row {index + 1}: {str(e)}")

    try:
        db.commit()
    except Exception as e:
        db.rollback()
        return {"error": f"Database commit failed: {str(e)}"}

    return {
        "updated_records": updated_count,
        "records_not_found": not_found_count,
        "updated_indices": updated_indices,
        "errors": errors
    }

# ============================================================================
# YEMEK CEKI (MEAL TICKETS) QUERIES
# ============================================================================

def get_yemek_cekileri(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    sube_id: Optional[int] = None,
    donem: Optional[int] = None
) -> List[YemekCeki]:
    """Get meal tickets with optional filtering."""
    stmt = select(YemekCeki)
    
    if sube_id is not None:
        stmt = stmt.where(YemekCeki.Sube_ID == sube_id)
    if donem is not None:
        # Donem is YYMM format. Example: 2602 -> Feb 2026
        year = 2000 + (donem // 100)
        month = donem % 100
        from sqlalchemy import extract
        stmt = stmt.where(
            (extract('year', YemekCeki.Tarih) == year) &
            (extract('month', YemekCeki.Tarih) == month)
        )
    
    stmt = stmt.order_by(YemekCeki.Tarih.desc())
    stmt = stmt.offset(skip).limit(limit)
    return db.scalars(stmt).all()

def get_yemek_ceki_by_id(db: Session, ceki_id: int) -> Optional[YemekCeki]:
    """Get a meal ticket by ID."""
    return db.get(YemekCeki, ceki_id)

def create_yemek_ceki(
    db: Session,
    data: dict,
    imaj: Optional[bytes] = None,
    imaj_adi: Optional[str] = None
) -> YemekCeki:
    """Create a new meal ticket."""
    new_ceki = YemekCeki(
        Kategori_ID=data.get('Kategori_ID'),
        Tarih=data.get('Tarih'),
        Tutar=data.get('Tutar'),
        Odeme_Tarih=data.get('Odeme_Tarih'),
        Ilk_Tarih=data.get('Ilk_Tarih'),
        Son_Tarih=data.get('Son_Tarih'),
        Sube_ID=data.get('Sube_ID'),
        Imaj=imaj,
        Imaj_Adi=imaj_adi
    )
    db.add(new_ceki)
    db.commit()
    db.refresh(new_ceki)
    return new_ceki

def delete_yemek_ceki(db: Session, ceki_id: int) -> bool:
    """Delete a meal ticket."""
    ceki = get_yemek_ceki_by_id(db, ceki_id)
    if not ceki:
        return False
    db.delete(ceki)
    db.commit()
    return True

def update_yemek_ceki(
    db: Session,
    ceki_id: int,
    data: dict,
    imaj: Optional[bytes] = None,
    imaj_adi: Optional[str] = None,
    clear_imaj: bool = False
) -> Optional[YemekCeki]:
    """Update a meal ticket."""
    ceki = get_yemek_ceki_by_id(db, ceki_id)
    if not ceki:
        return None
        
    if 'Kategori_ID' in data: ceki.Kategori_ID = data['Kategori_ID']
    if 'Tarih' in data: ceki.Tarih = data['Tarih']
    if 'Tutar' in data: ceki.Tutar = data['Tutar']
    if 'Odeme_Tarih' in data: ceki.Odeme_Tarih = data['Odeme_Tarih']
    if 'Ilk_Tarih' in data: ceki.Ilk_Tarih = data['Ilk_Tarih']
    if 'Son_Tarih' in data: ceki.Son_Tarih = data['Son_Tarih']
    if 'Sube_ID' in data: ceki.Sube_ID = data['Sube_ID']
    
    if clear_imaj:
        ceki.Imaj = None
        ceki.Imaj_Adi = None
    elif imaj is not None:
        ceki.Imaj = imaj
        ceki.Imaj_Adi = imaj_adi
        
    db.commit()
    db.refresh(ceki)
    return ceki

# ==========================================
# NAKIT QUERIES
# ==========================================

from app.models import Nakit
from sqlalchemy import extract

def get_nakitler(db: Session, sube_id: int = None, donem: int = None, limit: int = 1000) -> list[Nakit]:
    """
    Belirli Şube ve/veya döneme göre Nakit kayıtlarını getirir.
    Sıralama: Tarihe göre Artan (ASC)
    """
    query = db.query(Nakit)
    if sube_id:
        query = query.filter(Nakit.Sube_ID == sube_id)
    if donem:
        query = query.filter(Nakit.Donem == donem)
        
    return query.order_by(Nakit.Tarih.asc()).limit(limit).all()

def get_nakit_by_id(db: Session, nakit_id: int) -> Optional[Nakit]:
    """Nakit ID'sine göre tekil kayıt getirir."""
    return db.query(Nakit).filter(Nakit.Nakit_ID == nakit_id).first()

def create_nakit(db: Session, data: dict, imaj: Optional[bytes] = None, imaj_adi: Optional[str] = None) -> Nakit:
    """Yeni Nakit kaydı ekler."""
    yeni_nakit = Nakit(
        Tarih=data.get('Tarih'),
        Tutar=data.get('Tutar'),
        Tip=data.get('Tip', 'Bankaya Yatan'),
        Donem=data.get('Donem'),
        Sube_ID=data.get('Sube_ID'),
        Imaj=imaj,
        Imaj_Adı=imaj_adi
    )
    db.add(yeni_nakit)
    db.commit()
    db.refresh(yeni_nakit)
    return yeni_nakit

def update_nakit(db: Session, nakit_id: int, data: dict, imaj: Optional[bytes] = None, imaj_adi: Optional[str] = None, clear_imaj: bool = False) -> Optional[Nakit]:
    """Mevcut Nakit kaydını günceller. Opsiyonel resim güncelleme/silme barındırır."""
    db_nakit = get_nakit_by_id(db, nakit_id)
    if not db_nakit:
        return None

    if 'Tarih' in data: db_nakit.Tarih = data['Tarih']
    if 'Tutar' in data: db_nakit.Tutar = data['Tutar']
    if 'Tip' in data: db_nakit.Tip = data['Tip']
    if 'Donem' in data: db_nakit.Donem = data['Donem']
    if 'Sube_ID' in data: db_nakit.Sube_ID = data['Sube_ID']
            
    if clear_imaj:
        db_nakit.Imaj = None
        db_nakit.Imaj_Adı = None
    elif imaj is not None:
        db_nakit.Imaj = imaj
        db_nakit.Imaj_Adı = imaj_adi
        
    db.commit()
    db.refresh(db_nakit)
    return db_nakit

def delete_nakit(db: Session, nakit_id: int) -> bool:
    """Mevcut Nakit kaydını ID'sine göre siler."""
    db_nakit = get_nakit_by_id(db, nakit_id)
    if not db_nakit:
        return False
        
    db.delete(db_nakit)
    db.commit()
    return True

# ==========================================
# GELİR QUERIES (Matrix / Pivot Tablo İçin)
# ==========================================

from app.models import Gelir, Kategori, UstKategori
from datetime import date as _date
import calendar

def get_gelir_kategorileri(db: Session, can_view_gizli: bool = False):
    """
    Gelir Girişi ekranında sol sütunda (satır başlıkları) yer alacak 
    Kategorileri döner. Sadece Tip='Gelir' olanlar.
    """
    query = db.query(Kategori).filter(
        Kategori.Tip == 'Gelir',
        Kategori.Aktif_Pasif == True
    )
    if not can_view_gizli:
        query = query.filter(Kategori.Gizli == False)
        
    kategoriler = query.order_by(Kategori.Kategori_Adi).all()
        
    return kategoriler

def get_gelirler_by_donem(db: Session, sube_id: int, year: int, month: int) -> dict:
    """
    Belirli Şube, Yıl ve Ay için Gelir kayıtlarını döner.
    Dictionary yapısı şöyledir: { (Kategori_ID, Gun): Tutar ... }
    """
    query = db.query(Gelir).filter(Gelir.Sube_ID == sube_id)
    query = query.filter(extract('year', Gelir.Tarih) == year)
    query = query.filter(extract('month', Gelir.Tarih) == month)
    
    kayitlar = query.all()
    
    # Hücreleri (Matris) kolay okuyabilmek için mapleme yapıyoruz:
    matrix_data = {}
    for g in kayitlar:
        gun = g.Tarih.day
        kat_id = g.Kategori_ID
        matrix_data[(kat_id, gun)] = float(g.Tutar)
        
    return matrix_data

def get_gelir_ekstra_by_donem(db: Session, sube_id: int, year: int, month: int):
    """
    Belirli döneme ait GelirEkstra kayıtlarını çeker (örn: RobotPos_Tutar, ZRapor_Tutar)
    """
    from app.models import GelirEkstra
    kayitlar = db.query(GelirEkstra).filter(
        GelirEkstra.Sube_ID == sube_id,
        extract('year', GelirEkstra.Tarih) == year,
        extract('month', GelirEkstra.Tarih) == month
    ).all()
    
    ekstra_data = {}
    for r in kayitlar:
        gun = r.Tarih.day
        ekstra_data[gun] = {
            'RobotPos_Tutar': float(r.RobotPos_Tutar) if r.RobotPos_Tutar else 0.0,
            'ZRapor_Tutar': float(r.ZRapor_Tutar) if r.ZRapor_Tutar else 0.0,
            'Tabak_Sayisi': r.Tabak_Sayisi or 0
        }
    return ekstra_data

def get_gunluk_harcamalar_by_donem(db: Session, sube_id: int, year: int, month: int):
    """
    Belirli döneme ait Gunluk_Harcama (eFatura ve DigerHarcama) tablo değerlerini çeker.
    "FİŞ / FATURA" gösterimi (read-only) için kullanılır.
    Kategorisi 'Harcama e-Fatura' olan kayıtlar Harcama-Diğer toplamı dışında tutulur.
    DigerHarcama kayıtları Harcama_Tipi'ne göre gruplanır.
    """
    from app.models import DigerHarcama, EFatura, Kategori
    from sqlalchemy import extract, or_, func
    
    diger_harcamalar = db.query(DigerHarcama).outerjoin(
        Kategori, DigerHarcama.Kategori_ID == Kategori.Kategori_ID
    ).filter(
        DigerHarcama.Sube_ID == sube_id,
        extract('year', DigerHarcama.Belge_Tarihi) == year,
        extract('month', DigerHarcama.Belge_Tarihi) == month,
        DigerHarcama.Gunluk_Harcama == True,
        or_(
            Kategori.Kategori_ID == None,
            func.trim(Kategori.Kategori_Adi) != 'Harcama e-Fatura'
        )
    ).all()
    
    efaturalar = db.query(EFatura).filter(
        EFatura.Sube_ID == sube_id,
        extract('year', EFatura.Fatura_Tarihi) == year,
        extract('month', EFatura.Fatura_Tarihi) == month,
        EFatura.Gunluk_Harcama == True
    ).all()
    
    harcama_data = {
        'efatura': {},          # gun -> tutar
        'diger_tipler': {},     # tip -> { gun -> tutar, 'total': toplam_tutar }
        'diger_toplam': 0.0     # genel toplam
    }
    
    for h in diger_harcamalar:
        # Kategorisi 'Harcama e-Fatura' olan kayıtları hesaplama dışında tut
        if h.kategori and h.kategori.Kategori_Adi and h.kategori.Kategori_Adi.strip() == 'Harcama e-Fatura':
            continue
        gun = h.Belge_Tarihi.day
        tip = (h.Harcama_Tipi or 'Belirtilmemiş').strip()
        tutar = float(h.Tutar) if h.Tutar else 0.0
        
        if tip not in harcama_data['diger_tipler']:
            harcama_data['diger_tipler'][tip] = {'days': {}, 'total': 0.0}
        
        harcama_data['diger_tipler'][tip]['days'][gun] = harcama_data['diger_tipler'][tip]['days'].get(gun, 0.0) + tutar
        harcama_data['diger_tipler'][tip]['total'] += tutar
        harcama_data['diger_toplam'] += tutar
        
    for e in efaturalar:
        gun = e.Fatura_Tarihi.day
        tutar = float(e.Tutar) if e.Tutar else 0.0
        harcama_data['efatura'][gun] = harcama_data['efatura'].get(gun, 0.0) + tutar
        
    # Backward compatibility helper for harcama_data.get(g, {}).get('efatura') or get('diger')
    # We populate integer keys gun -> {'efatura': X, 'diger': Y}
    for g in range(1, 32):
        ef_val = harcama_data['efatura'].get(g, 0.0)
        dg_val = sum(t_data['days'].get(g, 0.0) for t_data in harcama_data['diger_tipler'].values())
        harcama_data[g] = {'efatura': ef_val, 'diger': dg_val}
        
    return harcama_data

def save_bulk_gelirler(db: Session, sube_id: int, year: int, month: int, payload_data: dict) -> bool:
    """
    Matrix üzerindeki değişiklikleri alır ve kaydeder.
    Gelir için key: "KategoriID-Gun" -> (örn: "23-5")
    GelirEkstra için key: "RobotPos-Gun" -> (örn: "RobotPos-5") veya "TabakSayisi-Gun"
    """
    from app.models import GelirEkstra
    try:
        # Gelir Tablosu Mevcutlar
        mevcut_query = db.query(Gelir).filter(
            Gelir.Sube_ID == sube_id,
            extract('year', Gelir.Tarih) == year,
            extract('month', Gelir.Tarih) == month
        ).all()
        mevcut_map = { (g.Kategori_ID, g.Tarih.day): g for g in mevcut_query }
        
        # GelirEkstra Tablosu Mevcutlar
        ekstra_query = db.query(GelirEkstra).filter(
            GelirEkstra.Sube_ID == sube_id,
            extract('year', GelirEkstra.Tarih) == year,
            extract('month', GelirEkstra.Tarih) == month
        ).all()
        ekstra_map = { e.Tarih.day: e for e in ekstra_query }
        
        for key, tutar_val in payload_data.items():
            if not key or tutar_val is None: continue
            
            parts = key.split('-')
            if len(parts) != 2: continue
            
            prefix = parts[0]
            gun = int(parts[1])
            
            gelir_tarihi = _date(year, month, gun)
            
            # GelirEkstra alanları ("RobotPos" gibi)
            if prefix in ['RobotPos', 'ZRapor', 'TabakSayisi']:
                try:
                    tutar = float(tutar_val)
                except ValueError:
                    tutar = 0.0
                    
                if gun in ekstra_map:
                    ekstra_kayit = ekstra_map[gun]
                    if prefix == 'RobotPos' and ekstra_kayit.RobotPos_Tutar != tutar:
                        ekstra_kayit.RobotPos_Tutar = tutar
                    elif prefix == 'ZRapor' and ekstra_kayit.ZRapor_Tutar != tutar:
                        ekstra_kayit.ZRapor_Tutar = tutar
                    elif prefix == 'TabakSayisi' and ekstra_kayit.Tabak_Sayisi != tutar:
                        ekstra_kayit.Tabak_Sayisi = int(tutar)
                else:
                    new_e = GelirEkstra(
                        Sube_ID=sube_id,
                        Tarih=gelir_tarihi,
                        RobotPos_Tutar=tutar if prefix == 'RobotPos' else 0.0,
                        ZRapor_Tutar=tutar if prefix == 'ZRapor' else 0.0,
                        Tabak_Sayisi=int(tutar) if prefix == 'TabakSayisi' else 0
                    )
                    db.add(new_e)
                    ekstra_map[gun] = new_e # add mapping so subsequent updates for same day reuse it
            else:
                # Normal Kategori Geliri
                try:
                    kat_id = int(prefix)
                    tutar = float(tutar_val)
                except ValueError:
                    continue
                
                if (kat_id, gun) in mevcut_map:
                    mevcut_kayit = mevcut_map[(kat_id, gun)]
                    if mevcut_kayit.Tutar != tutar:
                        mevcut_kayit.Tutar = tutar
                else:
                    new_g = Gelir(
                        Sube_ID=sube_id,
                        Kategori_ID=kat_id,
                        Tarih=gelir_tarihi,
                        Tutar=tutar
                    )
                    db.add(new_g)
                    
        db.commit()
        return True
    except Exception as e:
        db.rollback()
        print(f"Bulk Save Gelir Hatası: {e}")
        return False


# ============================================================================
# REPORT QUERIES
# ============================================================================

def get_odeme_raporu_data(
    db: Session,
    sube_id: int,
    donem_list: Optional[List[int]] = None,
    kategori_list: Optional[List[int]] = None
) -> dict:
    """
    Get grouped Odeme data for report: Donem -> Kategori -> Hesap_Adi
    """
    from decimal import Decimal
    from collections import defaultdict
    
    stmt = select(Odeme).where(Odeme.Sube_ID == sube_id)
    
    if donem_list:
        stmt = stmt.where(Odeme.Donem.in_(donem_list))
    
    if kategori_list:
        stmt = stmt.where(Odeme.Kategori_ID.in_(kategori_list))
        
    stmt = stmt.order_by(Odeme.Donem.desc(), Odeme.Tarih.desc())
    
    records = db.scalars(stmt).all()
    
    # Hierarchical grouping
    # structure: { donem: { kat_id: { hesap_adi: [details] } } }
    report_tree = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    
    # We need category names
    kat_ids = {r.Kategori_ID for r in records if r.Kategori_ID}
    kat_map = {}
    if kat_ids:
        kats = db.scalars(select(Kategori).where(Kategori.Kategori_ID.in_(list(kat_ids)))).all()
        kat_map = {k.Kategori_ID: k.Kategori_Adi for k in kats}
        
    for r in records:
        d = r.Donem or 0
        k_id = r.Kategori_ID or 0
        h_name = r.Hesap_Adi or "Tanımsız Hesap"
        
        report_tree[d][k_id][h_name].append(r)
        
    # Build final structure with totals
    data = []
    grand_total = Decimal('0')
    total_records = len(records)
    
    sorted_donemler = sorted(report_tree.keys(), reverse=True)
    
    for d in sorted_donemler:
        donem_total = Decimal('0')
        donem_count = 0
        kategoriler_list = []
        
        sorted_kat_ids = sorted(report_tree[d].keys())
        for k_id in sorted_kat_ids:
            kat_total = Decimal('0')
            kat_count = 0
            hesaplar_list = []
            kat_name = kat_map.get(k_id, "Kategorilendirilmemiş")
            
            sorted_hesaplar = sorted(report_tree[d][k_id].keys())
            for h_name in sorted_hesaplar:
                h_total = Decimal('0')
                h_count = 0
                details = []
                
                for r in report_tree[d][k_id][h_name]:
                    val = Decimal(str(r.Tutar or 0))
                    h_total += val
                    h_count += 1
                    details.append({
                        'Odeme_ID': r.Odeme_ID,
                        'Tarih': r.Tarih.strftime('%d.%m.%Y') if r.Tarih else '',
                        'Aciklama': r.Aciklama,
                        'Tutar': float(val),
                        'Tip': r.Tip
                    })
                
                hesaplar_list.append({
                    'hesap_adi': h_name,
                    'hesap_total': float(h_total),
                    'record_count': h_count,
                    'details': details
                })
                kat_total += h_total
                kat_count += h_count
                
            kategoriler_list.append({
                'kategori_id': k_id,
                'kategori_adi': kat_name,
                'kategori_total': float(kat_total),
                'record_count': kat_count,
                'banka_hesaplari': hesaplar_list
            })
            donem_total += kat_total
            donem_count += kat_count
            
        data.append({
            'donem': d,
            'donem_total': float(donem_total),
            'record_count': donem_count,
            'kategoriler': kategoriler_list
        })
        grand_total += donem_total
        
    return {
        'data': data,
        'totals': {
            'grand_total': float(grand_total)
        },
        'total_records': total_records
    }


def get_fatura_raporu_data(
    db: Session,
    sube_id: int,
    donem_list: Optional[List[int]] = None,
    kategori_list: Optional[List[int]] = None
) -> dict:
    """
    Get grouped EFatura data for report: Donem -> Kategori -> Fatura Details
    """
    from decimal import Decimal
    from collections import defaultdict
    
    stmt = select(EFatura).where(EFatura.Sube_ID == sube_id)
    
    if donem_list:
        stmt = stmt.where(EFatura.Donem.in_(donem_list))
    
    if kategori_list:
        stmt = stmt.where(EFatura.Kategori_ID.in_(kategori_list))
        
    stmt = stmt.order_by(EFatura.Donem.desc(), EFatura.Fatura_Tarihi.desc())
    
    records = db.scalars(stmt).all()
    
    # Hierarchical grouping
    # structure: { donem: { kat_id: [faturalar] } }
    report_tree = defaultdict(lambda: defaultdict(list))
    
    # We need category names
    kat_ids = {r.Kategori_ID for r in records if r.Kategori_ID}
    kat_map = {}
    if kat_ids:
        kats = db.scalars(select(Kategori).where(Kategori.Kategori_ID.in_(list(kat_ids)))).all()
        kat_map = {k.Kategori_ID: k.Kategori_Adi for k in kats}
        
    for r in records:
        d = r.Donem or 0
        k_id = r.Kategori_ID or 0
        report_tree[d][k_id].append(r)
        
    # Build final structure with totals
    data = []
    grand_total = Decimal('0')
    total_records = len(records)
    
    sorted_donemler = sorted(report_tree.keys(), reverse=True)
    
    for d in sorted_donemler:
        donem_total = Decimal('0')
        donem_count = 0
        kategoriler_list = []
        
        sorted_kat_ids = sorted(report_tree[d].keys())
        for k_id in sorted_kat_ids:
            kat_total = Decimal('0')
            kat_count = 0
            faturalar_list = []
            kat_name = kat_map.get(k_id, "Kategorilendirilmemiş")
            
            for r in report_tree[d][k_id]:
                val = Decimal(str(r.Tutar or 0))
                kat_total += val
                kat_count += 1
                faturalar_list.append({
                    'fatura_id': r.Fatura_ID,
                    'fatura_numarasi': r.Fatura_Numarasi,
                    'alici_unvani': r.Alici_Unvani,
                    'fatura_tarihi': r.Fatura_Tarihi.strftime('%d.%m.%Y') if r.Fatura_Tarihi else '',
                    'tutar': float(val),
                    'aciklama': r.Aciklama,
                    'giden_fatura': r.Giden_Fatura,
                    'ozel': r.Ozel,
                    'gunluk_harcama': r.Gunluk_Harcama
                })
            
            kategoriler_list.append({
                'kategori_id': k_id,
                'kategori_adi': kat_name,
                'kategori_total': float(kat_total),
                'record_count': kat_count,
                'faturalar': faturalar_list
            })
            donem_total += kat_total
            donem_count += kat_count
            
        data.append({
            'donem': d,
            'donem_total': float(donem_total),
            'record_count': donem_count,
            'kategoriler': kategoriler_list
        })
        grand_total += donem_total
        
    return {
        'data': data,
        'totals': {
            'grand_total': float(grand_total)
        },
        'total_records': total_records
    }


def get_fatura_diger_harcama_rapor(
    db: Session,
    sube_id: int,
    donem_list: Optional[List[int]] = None,
    kategori_list: Optional[List[int]] = None
) -> dict:
    """
    Combined report for EFatura (Incoming) and DigerHarcama.
    Grouped by Donem -> Kategori.
    """
    from decimal import Decimal
    from collections import defaultdict

    # 1. Query EFatura (Gelen Faturalar only)
    stmt_efatura = select(EFatura).where(
        EFatura.Sube_ID == sube_id,
        EFatura.Giden_Fatura == False
    )
    if donem_list:
        stmt_efatura = stmt_efatura.where(EFatura.Donem.in_(donem_list))
    if kategori_list:
        stmt_efatura = stmt_efatura.where(EFatura.Kategori_ID.in_(kategori_list))
    
    efatura_records = db.scalars(stmt_efatura).all()

    # 2. Query DigerHarcama
    stmt_diger = select(DigerHarcama).where(DigerHarcama.Sube_ID == sube_id)
    if donem_list:
        stmt_diger = stmt_diger.where(DigerHarcama.Donem.in_(donem_list))
    if kategori_list:
        stmt_diger = stmt_diger.where(DigerHarcama.Kategori_ID.in_(kategori_list))
        
    diger_records = db.scalars(stmt_diger).all()

    # 3. Combine and Group
    # structure: { donem: { kat_id: [records] } }
    report_tree = defaultdict(lambda: defaultdict(list))
    all_kat_ids = set()

    for r in efatura_records:
        d = r.Donem or 0
        k_id = r.Kategori_ID or 0
        all_kat_ids.add(k_id)
        report_tree[d][k_id].append({
            'type': 'EFatura',
            'id': r.Fatura_ID,
            'belge_numarasi': r.Fatura_Numarasi,
            'karsi_taraf_adi': r.Alici_Unvani,
            'tarih': r.Fatura_Tarihi,
            'tutar': r.Tutar,
            'aciklama': r.Aciklama,
            'etiket': 'e-Fatura',
            'ozel': r.Ozel,
            'gunluk_harcama': r.Gunluk_Harcama
        })

    for r in diger_records:
        d = r.Donem or 0
        k_id = r.Kategori_ID or 0
        all_kat_ids.add(k_id)
        report_tree[d][k_id].append({
            'type': 'DigerHarcama',
            'id': r.Harcama_ID,
            'belge_numarasi': r.Belge_Numarasi or '-',
            'karsi_taraf_adi': r.Alici_Adi,
            'tarih': r.Belge_Tarihi,
            'tutar': r.Tutar,
            'aciklama': r.Açıklama,
            'etiket': r.Harcama_Tipi,
            'ozel': False,
            'gunluk_harcama': r.Gunluk_Harcama
        })

    # Fetch category names
    kat_map = {}
    if all_kat_ids:
        kats = db.scalars(select(Kategori).where(Kategori.Kategori_ID.in_(list(all_kat_ids)))).all()
        kat_map = {k.Kategori_ID: k.Kategori_Adi for k in kats}

    # Build final structure with totals
    data = []
    grand_total = Decimal('0')
    total_records_count = len(efatura_records) + len(diger_records)
    
    sorted_donemler = sorted(report_tree.keys(), reverse=True)
    
    for d in sorted_donemler:
        donem_total = Decimal('0')
        donem_count = 0
        kategoriler_list = []
        
        # Sort categories by name
        kat_ids_in_donem = list(report_tree[d].keys())
        # Sort by category name from kat_map, "Bilinmiyor" for 0
        kat_ids_in_donem.sort(key=lambda x: kat_map.get(x, "Bilinmiyor") if x != 0 else "ZZZ")

        for k_id in kat_ids_in_donem:
            kat_total = Decimal('0')
            kat_count = 0
            kayitlar_list = []
            kat_name = kat_map.get(k_id, "Kategorilendirilmemiş")
            
            # Sort records within category by date desc, then by name
            records_in_kat = report_tree[d][k_id]
            records_in_kat.sort(key=lambda x: (x['tarih'], x['karsi_taraf_adi']), reverse=True)

            for r in records_in_kat:
                val = Decimal(str(r['tutar'] or 0))
                kat_total += val
                kat_count += 1
                
                # Format for display
                rec_copy = r.copy()
                rec_copy['tarih'] = r['tarih'].strftime('%Y-%m-%d') if r['tarih'] else ''
                rec_copy['tutar'] = float(val)
                kayitlar_list.append(rec_copy)
            
            kategoriler_list.append({
                'kategori_id': k_id,
                'kategori_adi': kat_name,
                'kategori_total': float(kat_total),
                'record_count': kat_count,
                'kayitlar': kayitlar_list
            })
            donem_total += kat_total
            donem_count += kat_count
            
        data.append({
            'donem': d,
            'donem_total': float(donem_total),
            'record_count': donem_count,
            'kategoriler': kategoriler_list
        })
        grand_total += donem_total
        
    return {
        'data': data,
        'totals': {
            'grand_total': float(grand_total)
        },
        'total_records': total_records_count
    }

def get_pos_kontrol_dashboard_data(db: Session, sube_id: int, donem: int):
    """
    Get POS reconciliation data for a specific branch and period.
    donem is in YYMM format (e.g., 2603 for March 2026).
    """
    from datetime import date, timedelta
    from decimal import Decimal
    from sqlalchemy import and_
    import calendar

    # Convert donem (YYMM) to date range
    year = 2000 + (donem // 100)
    month = donem % 100
    
    _, last_day_num = calendar.monthrange(year, month)
    start_date = date(year, month, 1)
    end_date = date(year, month, last_day_num)

    # 1. Identify Categories
    # Gelir POS Category
    stmt_pos = select(Kategori).where(Kategori.Kategori_Adi == "POS")
    pos_kat = db.scalars(stmt_pos).first()
    pos_kat_id = pos_kat.Kategori_ID if pos_kat else None

    # Odeme Kredi Karti Category
    stmt_kk = select(Kategori).where(Kategori.Kategori_Adi == "Kredi Kartı Ödemesi")
    kk_kat = db.scalars(stmt_kk).first()
    kk_kat_id = kk_kat.Kategori_ID if kk_kat else None

    # Bank Commission/Fee Category (Legacy used ID 81)
    stmt_kesinti = select(Kategori).where(
        (Kategori.Kategori_Adi == "Banka Komisyon") | 
        (Kategori.Kategori_ID == 81)
    )
    kesinti_kat = db.scalars(stmt_kesinti).first()
    kesinti_kat_id = kesinti_kat.Kategori_ID if kesinti_kat else 81 # Fallback to 81

    # 2. Fetch Data
    # Gelir records
    stmt_gelir = select(Gelir).where(
        and_(
            Gelir.Sube_ID == sube_id,
            Gelir.Kategori_ID == pos_kat_id,
            Gelir.Tarih >= start_date,
            Gelir.Tarih <= end_date
        )
    )
    gelir_records = db.scalars(stmt_gelir).all()
    gelir_map = {}
    for r in gelir_records:
        gelir_map[r.Tarih] = gelir_map.get(r.Tarih, Decimal('0')) + r.Tutar

    # POS Hareketleri
    stmt_pos_h = select(POSHareketleri).where(
        and_(
            POSHareketleri.Sube_ID == sube_id,
            POSHareketleri.Islem_Tarihi >= start_date,
            POSHareketleri.Islem_Tarihi <= end_date
        )
    )
    pos_h_records = db.scalars(stmt_pos_h).all()
    pos_h_map = {}
    for r in pos_h_records:
        if r.Islem_Tarihi not in pos_h_map:
            pos_h_map[r.Islem_Tarihi] = {
                'islem': Decimal('0'),
                'kesinti': Decimal('0'),
                'net': Decimal('0'),
                'matched_odeme': Decimal('0')
            }
        pos_h_map[r.Islem_Tarihi]['islem'] += r.Islem_Tutari
        pos_h_map[r.Islem_Tarihi]['kesinti'] += r.Kesinti_Tutari
        pos_h_map[r.Islem_Tarihi]['net'] += r.Net_Tutar

    # Odeme records
    stmt_odeme = select(Odeme).where(
        and_(
            Odeme.Sube_ID == sube_id,
            Odeme.Tarih >= start_date,
            Odeme.Tarih <= end_date + timedelta(days=5) # Some payments might land a few days later
        )
    )
    odeme_records = db.scalars(stmt_odeme).all()
    
    # Organize Odeme for matching
    # Map by (Tarih, Tutar) for KK payments
    kk_odeme_map = {}
    for r in odeme_records:
        if r.Kategori_ID == kk_kat_id:
            key = (r.Tarih, r.Tutar)
            kk_odeme_map[key] = kk_odeme_map.get(key, 0) + 1

    # Kesinti (Bank Fees) from Odeme - usually recorded on the day it hits the bank
    kesinti_odeme_map = {}
    for r in odeme_records:
        if r.Kategori_ID == kesinti_kat_id:
            # Bank fees are usually negative in database if it's an 'Odeme' but here we want positive for display
            kesinti_odeme_map[r.Tarih] = kesinti_odeme_map.get(r.Tarih, Decimal('0')) + abs(r.Tutar)

    # 3. Process Matching
    # Re-process POS Hareketleri for Odeme matching based on Hesaba_Gecis
    for r in pos_h_records:
        key = (r.Hesaba_Gecis, r.Islem_Tutari)
        if key in kk_odeme_map and kk_odeme_map[key] > 0:
            pos_h_map[r.Islem_Tarihi]['matched_odeme'] += r.Islem_Tutari
            kk_odeme_map[key] -= 1

    # 4. Generate Daily Response
    today = date.today()
    results = []
    curr = start_date
    ok_count = 0
    fail_count = 0
    
    while curr <= end_date:
        # Tarihi bugun ve ileri tarihler gosterilmez, uyumlu sayilmaz
        if curr >= today:
            break

        g_pos = gelir_map.get(curr, Decimal('0'))
        p_data = pos_h_map.get(curr, {
            'islem': Decimal('0'),
            'kesinti': Decimal('0'),
            'net': Decimal('0'),
            'matched_odeme': Decimal('0')
        })
        
        # In the report, 'Odeme' field usually shows what bank sent vs what arrived
        # But per the logic, the 'Odeme' column in the dashboard is the sum of matched KK payments
        o_val = p_data['matched_odeme']
        
        # Bank fees for the NEXT day (as per legacy logic, fees might be logged differently)
        next_day = curr + timedelta(days=1)
        o_kesinti = kesinti_odeme_map.get(next_day, Decimal('0'))
        
        # Kontrol POS: Gelir POS == POS Hareketleri
        # Kural: GELİR POS ve Pos Hareketleri 2si de sıfırsa bunları uyumsuz say
        if g_pos == Decimal('0') and p_data['islem'] == Decimal('0'):
            k_pos = "FAIL"
        else:
            k_pos = "OK" if abs(g_pos - p_data['islem']) < Decimal('0.05') else "FAIL"
        
        # Kontrol Kesinti: POS Kesinti == Odeme Kesinti
        k_kesinti = "OK" if abs(p_data['kesinti'] - o_kesinti) < Decimal('0.05') else "FAIL"
        
        # Durumun uyumlu olup olmadığı KTR POS (Gelir POS == POS Hareketleri)
        if k_pos == "OK":
            ok_count += 1
        else:
            fail_count += 1

        results.append({
            'Tarih': curr,
            'Gelir_POS': g_pos,
            'POS_Hareketleri': p_data['islem'],
            'POS_Kesinti': p_data['kesinti'],
            'POS_Net': p_data['net'],
            'Odeme': o_val,
            'Odeme_Kesinti': o_kesinti,
            'Odeme_Net': o_val - o_kesinti,
            'Kontrol_POS': k_pos,
            'Kontrol_Kesinti': k_kesinti
        })
        curr += timedelta(days=1)

    total_days = len(results)
    success_rate = (ok_count / total_days * 100) if total_days > 0 else 0
    
    return {
        'data': results,
        'summary': {
            'total': total_days,
            'ok': ok_count,
            'fail': fail_count,
            'success_rate': f"{success_rate:.1f}%"
        }
    }

def get_online_kontrol_dashboard_data(db: Session, sube_id: int, donem: int):
    """
    Get Online platform reconciliation data.
    Matches Gelir (System) vs B2BEkstre (Bank/Platform Virman) vs EFatura (Commission).
    """
    from datetime import date
    from decimal import Decimal
    from sqlalchemy import and_, or_
    import calendar

    # Date range
    year = 2000 + (donem // 100)
    month = donem % 100
    _, last_day_num = calendar.monthrange(year, month)
    start_date = date(year, month, 1)
    end_date = date(year, month, last_day_num)

    platforms = [
        {"id": "yemeksepeti", "label": "Yemek Sepeti Online", "keywords": ["Yemek Sepeti", "Yemeksepeti"]},
        {"id": "trendyol", "label": "Trendyol Online", "keywords": ["Trendyol"]},
        {"id": "getir", "label": "Getir Online", "keywords": ["Getir"]},
        {"id": "migros", "label": "Migros Yemek Online", "keywords": ["Migros Yemek", "MigrosYemek", "Migros"]},
    ]

    results = []

    for p in platforms:
        # 1. Gelir Toplam (Whole Month)
        p_keywords = p["keywords"]
        kat_filters = or_(*[Kategori.Kategori_Adi.ilike(f"%{k}%") for k in p_keywords])
        
        # All Gelir records for this platform in this period (to avoid repeated queries)
        stmt_all_gelir = select(Gelir).join(Kategori).where(
            and_(
                Gelir.Sube_ID == sube_id,
                Gelir.Tarih >= start_date,
                Gelir.Tarih <= end_date,
                kat_filters
            )
        ).order_by(Gelir.Tarih)
        all_gelir = db.scalars(stmt_all_gelir).all()
        gelir_toplam = sum((g.Tutar for g in all_gelir), Decimal('0'))

        # 2. Virman Records (B2BEkstre.Alacak < 0)
        ekstre_filters = or_(*[B2BEkstre.Aciklama.ilike(f"%{k}%") for k in p_keywords])
        stmt_virman = select(B2BEkstre).where(
            and_(
                B2BEkstre.Sube_ID == sube_id,
                B2BEkstre.Tarih >= start_date,
                B2BEkstre.Tarih <= end_date,
                B2BEkstre.Alacak < 0,
                ekstre_filters,
                B2BEkstre.Aciklama.ilike('%Virman%')
            )
        ).order_by(B2BEkstre.Tarih)
        virman_records_raw = db.scalars(stmt_virman).all()
        # Tekrar eden kayıtlarda (Açıklama ve Alacak tutarı aynı olan) bir kaydı al, diğerlerini göz ardı et
        seen_virman = set()
        virman_records = []
        for r in virman_records_raw:
            key = ((r.Aciklama or '').strip().lower(), round(Decimal(str(r.Alacak)), 2))
            if key in seen_virman:
                continue
            seen_virman.add(key)
            virman_records.append(r)

        toplam_virman = sum((abs(r.Alacak) for r in virman_records), Decimal('0'))
        
        # Calculate Detail Rows
        details = []
        prev_day = 0 # Track last processed day for range fallback
        for v in virman_records:
            v_tutar = abs(v.Alacak)
            v_day = v.Tarih.day
            
            # Determine Day Range
            # 1. Try to parse from description (e.g., "01.03-07.03" or "01-14")
            start_d, end_d = None, None
            import re
            # Improved regex to handle DD.MM-DD.MM or DD-DD formats
            # We look for two numbers separated by a dash, potentially skipping months/years
            match = re.search(r'(\d{1,2})\.?\d{0,2}\s*[\-]\s*(\d{1,2})\.\d{2}', v.Aciklama or "")
            if not match:
                # Try simpler DD-DD
                match = re.search(r'(\d{1,2})\s*[\-]\s*(\d{1,2})', v.Aciklama or "")
            
            if match:
                start_d = int(match.group(1))
                end_d = int(match.group(2))
            else:
                # Fallback: Range from previous virman date + 1 until current virman date
                start_d = prev_day + 1
                end_d = v_day
            
            # Calculate matching Gelir for this range
            v_gelir_tutar = sum(
                (g.Tutar for g in all_gelir if start_d <= g.Tarih.day <= end_d), 
                Decimal('0')
            )
            
            details.append({
                'virman_tutar': v_tutar,
                'gelir_tutar': v_gelir_tutar,
                'fark': v_tutar - v_gelir_tutar,
                'virman_son_gun': v_day,
                'aciklama': v.Aciklama
            })
            prev_day = v_day

        # Summary calculations
        virman_son_gun = max((r.Tarih.day for r in virman_records), default=None)
        kismi_gelir = gelir_toplam 

        # 4. Komisyon
        stmt_borc_komisyon = select(func.sum(B2BEkstre.Borc)).where(
            and_(
                B2BEkstre.Sube_ID == sube_id,
                B2BEkstre.Tarih >= start_date,
                B2BEkstre.Tarih <= end_date,
                B2BEkstre.Aciklama.ilike('%Komisyon%'),
                ekstre_filters
            )
        )
        komisyon_b2b = db.execute(stmt_borc_komisyon).scalar() or Decimal('0')

        if komisyon_b2b > 0:
            komisyon_toplam = komisyon_b2b
        else:
            stmt_komisyon_ef = select(func.sum(EFatura.Tutar)).where(
                and_(
                    EFatura.Sube_ID == sube_id,
                    EFatura.Donem == donem,
                    EFatura.Giden_Fatura == False,
                    EFatura.Aciklama.ilike('%Komisyon%'),
                    or_(*[EFatura.Aciklama.ilike(f"%{k}%") for k in p_keywords])
                )
            )
            komisyon_toplam = db.execute(stmt_komisyon_ef).scalar() or Decimal('0')

        fark = toplam_virman - kismi_gelir
        komisyon_yuzde = (komisyon_toplam / gelir_toplam * 100) if gelir_toplam > 0 else Decimal('0')

        results.append({
            'platform': p['label'],
            'gelir_toplam': gelir_toplam,
            'virman_son_gun': virman_son_gun or 'N/A',
            'toplam_virman': toplam_virman,
            'kismi_gelir': kismi_gelir,
            'fark': fark,
            'komisyon_toplam': komisyon_toplam,
            'komisyon_yuzde': komisyon_yuzde,
            'yuzde': (toplam_virman / gelir_toplam * 100) if gelir_toplam > 0 else Decimal('0'),
            'details': details
        })

    # Summary Row (Genel Toplam)
    genel_toplam = {
        'platform': 'GENEL TOPLAM',
        'gelir_toplam': sum((r['gelir_toplam'] for r in results), Decimal('0')),
        'virman_son_gun': 'N/A',
        'toplam_virman': sum((r['toplam_virman'] for r in results), Decimal('0')),
        'kismi_gelir': sum((r['kismi_gelir'] for r in results), Decimal('0')),
        'fark': sum((r['fark'] for r in results), Decimal('0')),
        'komisyon_toplam': sum((r['komisyon_toplam'] for r in results), Decimal('0')),
        'komisyon_yuzde': Decimal('0'),
        'yuzde': Decimal('0')
    }
    if genel_toplam['gelir_toplam'] > 0:
        genel_toplam['komisyon_yuzde'] = (genel_toplam['komisyon_toplam'] / genel_toplam['gelir_toplam'] * 100)
        genel_toplam['yuzde'] = (genel_toplam['toplam_virman'] / genel_toplam['gelir_toplam'] * 100)

    return {
        'data': results,
        'summary': genel_toplam
    }


def get_yemek_ceki_kontrol_dashboard_data(db: Session, sube_id: int, donem: int):
    """
    Get Yemek Çeki (Meal Voucher) reconciliation data.
    Matches legacy logic exactly:
    - Period split (Onceki/Sonraki donem)
    - YemekCeki model as base
    - Cari/EFatura matching
    """
    from datetime import date, timedelta
    from decimal import Decimal
    from sqlalchemy import and_, or_, func, select, text
    import calendar
    from app.models import Kategori, Gelir, EFatura, Odeme, Cari, YemekCeki, Deger

    # Date range
    year = 2000 + (donem // 100)
    month = donem % 100
    _, last_day_num = calendar.monthrange(year, month)
    period_start = date(year, month, 1)
    period_end = date(year, month, last_day_num)

    # 0. Get Coefficient (Deger)
    from decimal import Decimal, ROUND_HALF_UP
    stmt_coeff = select(Deger.Deger).where(
        and_(
            Deger.Deger_Adi == "Yemek Çeki Ödeme",
            Deger.Gecerli_Baslangic_Tarih <= period_end,
            Deger.Gecerli_Bitis_Tarih >= period_start
        )
    ).order_by(Deger.Gecerli_Baslangic_Tarih.desc())
    coeff = db.execute(stmt_coeff).scalar()
    if coeff is None:
        coeff = Decimal('0.9345455')
    else:
        coeff = Decimal(str(coeff))

    # 1. Target Categories (UstKategori ID 3: Yemek Çeki)
    stmt_kats = select(Kategori).where(Kategori.Ust_Kategori_ID == 3)
    kategoriler = db.scalars(stmt_kats).all()
    kat_ids = [k.Kategori_ID for k in kategoriler]

    # 1c. Fetch all Cekler for the period first to determine overall date range
    stmt_all_cekler = select(YemekCeki).where(
        and_(
            YemekCeki.Sube_ID == sube_id,
            YemekCeki.Kategori_ID.in_(kat_ids),
            YemekCeki.Ilk_Tarih <= period_end,
            YemekCeki.Son_Tarih >= period_start
        )
    )
    all_cekler = db.scalars(stmt_all_cekler).all()

    # Genişletilmiş çek listesi: dönem dışı ama yakın periyotta (±45 gün) olan çekleri de al.
    # Bu liste yalnızca çapraz dönem ödeme eşleştirmesi için kullanılır.
    _extended_window = timedelta(days=45)
    stmt_all_cekler_ext = select(YemekCeki).where(
        and_(
            YemekCeki.Sube_ID == sube_id,
            YemekCeki.Kategori_ID.in_(kat_ids),
            YemekCeki.Son_Tarih >= period_start - _extended_window,
            YemekCeki.Son_Tarih <= period_end + _extended_window
        )
    )
    all_cekler_extended = db.scalars(stmt_all_cekler_ext).all()
    
    if not all_cekler and not kategoriler:
        return {'results': [], 'totals': {}, 'stats': {}}

    # Determine broad date range for bulk fetching Gelir
    min_date = period_start
    max_date = period_end
    for c in all_cekler:
        if c.Ilk_Tarih < min_date: min_date = c.Ilk_Tarih
        if c.Son_Tarih > max_date: max_date = c.Son_Tarih
    # Genişletilmiş çekler de tarih aralığını etkileyebilir (çapraz dönem için)
    for c in all_cekler_extended:
        if c.Ilk_Tarih < min_date: min_date = c.Ilk_Tarih
        if c.Son_Tarih > max_date: max_date = c.Son_Tarih

    # 2. Bulk Fetch Gelir sums grouped by Category and Date
    stmt_bulk_gelir = select(Gelir.Kategori_ID, Gelir.Tarih, func.sum(Gelir.Tutar)).where(
        and_(
            Gelir.Sube_ID == sube_id,
            Gelir.Kategori_ID.in_(kat_ids),
            Gelir.Tarih >= min_date,
            Gelir.Tarih <= max_date
        )
    ).group_by(Gelir.Kategori_ID, Gelir.Tarih)
    
    gelir_lookup = {} # (kat_id, date) -> Decimal
    for kid, dt, tsum in db.execute(stmt_bulk_gelir).all():
        gelir_lookup[(kid, dt)] = tsum

    def get_gelir_sum(kid, s_date, e_date):
        total = Decimal('0')
        curr = s_date
        while curr <= e_date:
            total += gelir_lookup.get((kid, curr), Decimal('0'))
            curr += timedelta(days=1)
        return total

    # 3. Bulk Fetch EFatura for matching (Sales invoices only)
    stmt_bulk_fat = select(EFatura).where(
        and_(
            EFatura.Sube_ID == sube_id,
            EFatura.Giden_Fatura == True,
            EFatura.Fatura_Tarihi >= min_date,
            EFatura.Fatura_Tarihi <= func.date_add(max_date, text("INTERVAL 100 DAY"))
        )
    ).order_by(EFatura.Fatura_Tarihi.desc())
    all_fat_matches = db.scalars(stmt_bulk_fat).all()

    # 4. Bulk Fetch Odemeler for matching
    payment_kat_mapping = {}
    for kat in kategoriler:
        search_name = kat.Kategori_Adi.strip().replace("Metropal", "Metropol")
        stmt_pay_kat = select(Kategori.Kategori_ID).where(
            and_(
                Kategori.Kategori_Adi.ilike(f"%{search_name}%"),
                Kategori.Kategori_Adi.ilike("%Ödem%")
            )
        )
        payment_kat_mapping[kat.Kategori_ID] = db.execute(stmt_pay_kat).scalar()
    
    pay_kat_ids = [v for v in payment_kat_mapping.values() if v]
    all_odeme_matches = []
    if pay_kat_ids:
        stmt_bulk_odeme = select(Odeme).where(
            and_(
                Odeme.Sube_ID == sube_id,
                Odeme.Kategori_ID.in_(pay_kat_ids),
                Odeme.Tarih >= min_date,
                Odeme.Tarih <= func.date_add(max_date, text("INTERVAL 130 DAY"))
            )
        ).order_by(Odeme.Tarih)
        all_odeme_matches = db.scalars(stmt_bulk_odeme).all()

    # Generic Summary Stats
    total_gelir = Decimal('0')
    total_donem_tutar = Decimal('0')
    kontrol_edilen_kayit = 0

    results = []

    for kat in kategoriler:
        pay_kat_id = payment_kat_mapping.get(kat.Kategori_ID)

        # 1a. Aylık Gelir for this category (from lookup)
        grup_aylik_gelir = get_gelir_sum(kat.Kategori_ID, period_start, period_end)

        # 1c. Cekler for this specific category
        cekler = [c for c in all_cekler if c.Kategori_ID == kat.Kategori_ID]

        # Genişletilmiş çek listesi: çapraz dönem eşleştirmesi için kullanılır
        cekler_extended = [c for c in all_cekler_extended if c.Kategori_ID == kat.Kategori_ID]

        cek_rows = []
        grup_donem_tutar_total = Decimal('0')

        for cek in cekler:
            # 1. Proportional Distribution Logic (using lookup)
            onceki_gelir = get_gelir_sum(kat.Kategori_ID, cek.Ilk_Tarih, period_start - timedelta(days=1))
            
            overlap_start = max(cek.Ilk_Tarih, period_start)
            overlap_end = min(cek.Son_Tarih, period_end)
            mevcut_gelir = get_gelir_sum(kat.Kategori_ID, overlap_start, overlap_end)
            
            sonraki_gelir = get_gelir_sum(kat.Kategori_ID, period_end + timedelta(days=1), cek.Son_Tarih)

            toplam_donem_geliri = onceki_gelir + mevcut_gelir + sonraki_gelir
            
            onceki_donem_tutar = Decimal('0')
            sonraki_donem_tutar = Decimal('0')
            donem_tutar = Decimal('0')

            if toplam_donem_geliri > 0:
                onceki_donem_tutar = ((onceki_gelir / toplam_donem_geliri) * cek.Tutar).quantize(Decimal('0.01'))
                sonraki_donem_tutar = ((sonraki_gelir / toplam_donem_geliri) * cek.Tutar).quantize(Decimal('0.01'))
                donem_tutar = cek.Tutar - onceki_donem_tutar - sonraki_donem_tutar
            else:
                has_onceki = (cek.Ilk_Tarih < period_start)
                has_sonraki = (cek.Son_Tarih > period_end)
                num_periods = (1 if has_onceki else 0) + 1 + (1 if has_sonraki else 0)
                base_val = (cek.Tutar / num_periods).quantize(Decimal('0.01'))
                if has_onceki: onceki_donem_tutar = base_val
                if has_sonraki: sonraki_donem_tutar = base_val
                donem_tutar = cek.Tutar - onceki_donem_tutar - sonraki_donem_tutar

            # 2. Fatura Matching (In Memory)
            fat_match = None
            for f in all_fat_matches:
                if abs(f.Tutar - cek.Tutar) <= 2.0:
                    if f.Fatura_Tarihi <= cek.Son_Tarih + timedelta(days=95):
                        if not fat_match or abs(f.Tutar - cek.Tutar) < abs(fat_match.Tutar - cek.Tutar):
                            fat_match = f
                        elif abs(f.Tutar - cek.Tutar) == abs(fat_match.Tutar - cek.Tutar):
                            if f.Fatura_Tarihi > fat_match.Fatura_Tarihi:
                                fat_match = f

            # 3. Odeme Matching (In Memory)
            odeme_info = None
            expected_odeme_tutar = cek.Tutar * coeff
            if pay_kat_id:
                limit_date_odeme = cek.Son_Tarih + timedelta(days=120)
                best_odeme = None
                # 3a. First check for direct 1-to-1 match
                for o in all_odeme_matches:
                    if o.Kategori_ID == pay_kat_id:
                        if o.Tarih >= cek.Son_Tarih and o.Tarih <= limit_date_odeme:
                            if abs(o.Tutar - expected_odeme_tutar) <= 1.0:
                                if not best_odeme or abs(o.Tutar - expected_odeme_tutar) < abs(best_odeme.Tutar - expected_odeme_tutar):
                                    best_odeme = o
                if best_odeme:
                    odeme_info = {'tarih': best_odeme.Tarih, 'tutar': best_odeme.Tutar}
                else:
                    # 3b. Group match: Check if multiple checks share the same date OR close invoice/check dates (+/- 3 days)
                    # and a single combined payment was made
                    # First check exact same Son_Tarih
                    same_date_cekler = [c for c in cekler if c.Son_Tarih == cek.Son_Tarih]
                    if len(same_date_cekler) > 1:
                        group_total_tutar = sum(c.Tutar for c in same_date_cekler)
                        group_expected_odeme = group_total_tutar * coeff
                        best_group_odeme = None
                        for o in all_odeme_matches:
                            if o.Kategori_ID == pay_kat_id:
                                if o.Tarih >= cek.Son_Tarih and o.Tarih <= limit_date_odeme:
                                    if abs(o.Tutar - group_expected_odeme) <= 1.0:
                                        if not best_group_odeme or abs(o.Tutar - group_expected_odeme) < abs(best_group_odeme.Tutar - group_expected_odeme):
                                            best_group_odeme = o
                        if best_group_odeme:
                            proportional_share = (cek.Tutar / group_total_tutar * best_group_odeme.Tutar).quantize(Decimal('0.01'))
                            if cek.ID == same_date_cekler[-1].ID:
                                other_shares = sum(
                                    (c.Tutar / group_total_tutar * best_group_odeme.Tutar).quantize(Decimal('0.01'))
                                    for c in same_date_cekler[:-1]
                                )
                                proportional_share = best_group_odeme.Tutar - other_shares
                            odeme_info = {'tarih': best_group_odeme.Tarih, 'tutar': proportional_share}

                    # If not matched yet, check candidate partner checks in the same category.
                    # Use cekler_extended (±45 days) so cross-period combined payments are detected.
                    # Son_Tarih within ±15 days covers weekly-staggered Multinet/similar checks.
                    if not odeme_info:
                        for other_c in cekler_extended:
                            if other_c.ID == cek.ID:
                                continue

                            # Check date closeness: Son_Tarih within 15 days OR invoice dates within 3 days
                            is_close_date = False
                            if abs((other_c.Son_Tarih - cek.Son_Tarih).days) <= 15:
                                is_close_date = True
                            elif fat_match:
                                # find other check's invoice
                                other_fat = None
                                for f in all_fat_matches:
                                    if abs(f.Tutar - other_c.Tutar) <= 2.0 and f.Fatura_Tarihi <= other_c.Son_Tarih + timedelta(days=95):
                                        if not other_fat or abs(f.Tutar - other_c.Tutar) < abs(other_fat.Tutar - other_c.Tutar):
                                            other_fat = f
                                if other_fat and abs((other_fat.Fatura_Tarihi - fat_match.Fatura_Tarihi).days) <= 3:
                                    is_close_date = True

                            if is_close_date:
                                pair_total_tutar = cek.Tutar + other_c.Tutar
                                pair_expected_odeme = pair_total_tutar * coeff
                                min_limit_tarih = min(cek.Son_Tarih, other_c.Son_Tarih)
                                max_limit_tarih = max(cek.Son_Tarih, other_c.Son_Tarih) + timedelta(days=120)
                                best_pair_odeme = None
                                for o in all_odeme_matches:
                                    if o.Kategori_ID == pay_kat_id:
                                        if o.Tarih >= min_limit_tarih and o.Tarih <= max_limit_tarih:
                                            if abs(o.Tutar - pair_expected_odeme) <= 1.0:
                                                if not best_pair_odeme or abs(o.Tutar - pair_expected_odeme) < abs(best_pair_odeme.Tutar - pair_expected_odeme):
                                                    best_pair_odeme = o
                                if best_pair_odeme:
                                    # Proportionally distribute payment
                                    if cek.ID < other_c.ID:
                                        proportional_share = (cek.Tutar / pair_total_tutar * best_pair_odeme.Tutar).quantize(Decimal('0.01'))
                                    else:
                                        other_share = (other_c.Tutar / pair_total_tutar * best_pair_odeme.Tutar).quantize(Decimal('0.01'))
                                        proportional_share = best_pair_odeme.Tutar - other_share
                                    odeme_info = {'tarih': best_pair_odeme.Tarih, 'tutar': proportional_share}
                                    break

            # 4. Gelir Tutar Check (Range: Ilk_Tarih to Son_Tarih)
            gelir_tutar = get_gelir_sum(kat.Kategori_ID, cek.Ilk_Tarih, cek.Son_Tarih)

            delta_days = 0
            if odeme_info and cek.Odeme_Tarih:
                delta_days = (odeme_info['tarih'] - cek.Odeme_Tarih).days

            cek_rows.append({
                'id': cek.ID,
                'label': cek.Imaj_Adi if cek.Imaj_Adi else '-',
                'gelir_tutar': gelir_tutar,
                'ilk_tarih': cek.Ilk_Tarih,
                'son_tarih': cek.Son_Tarih,
                'tutar': cek.Tutar,
                'onceki_donem': onceki_donem_tutar,
                'sonraki_donem': sonraki_donem_tutar,
                'donem_tutar': donem_tutar,
                'fark': Decimal('0'),
                'fatura_durumu': 'KESİLDİ' if fat_match else 'BEKLEMEDE',
                'fatura_tarihi': fat_match.Fatura_Tarihi if fat_match else None,
                'exp_odeme_tarihi': cek.Odeme_Tarih,
                'odeme_tarihi': odeme_info['tarih'] if odeme_info else None,
                'odeme_tutari': odeme_info['tutar'] if odeme_info else Decimal('0'),
                'gun_farki': delta_days,
                'is_total_row': False
            })
            grup_donem_tutar_total += donem_tutar
            kontrol_edilen_kayit += 1

        # Platform Summary row (Header)
        platform_summary = {
            'label': kat.Kategori_Adi,
            'ilk_tarih': None,
            'son_tarih': None,
            'tutar': grup_aylik_gelir,
            'onceki_donem': Decimal('0'),
            'sonraki_donem': Decimal('0'),
            'donem_tutar': grup_donem_tutar_total,
            'fark': grup_donem_tutar_total - grup_aylik_gelir,
            'fatura_durumu': '-',
            'fatura_tarihi': None,
            'odeme_tarihi': None,
            'odeme_tutari': Decimal('0'),
            'is_total_row': True
        }

        if cek_rows or grup_aylik_gelir > 0:
            results.append([platform_summary] + cek_rows)
            total_gelir += grup_aylik_gelir
            total_donem_tutar += grup_donem_tutar_total

    total_fark = total_donem_tutar - total_gelir

    # Ödeme günlerine göre toplam tutarlar (tahsil edilmiş ödemeler)
    odeme_gunleri_map = {}
    for group in results:
        kat_adi = group[0]['label']
        for row in group[1:]:
            ot = row.get('odeme_tarihi')
            tutar = row.get('odeme_tutari') or Decimal('0')
            if ot and tutar > Decimal('0'):
                if ot not in odeme_gunleri_map:
                    odeme_gunleri_map[ot] = {'tarih': ot, 'toplam': Decimal('0'), 'platformlar': {}}
                odeme_gunleri_map[ot]['toplam'] += tutar
                odeme_gunleri_map[ot]['platformlar'][kat_adi] = odeme_gunleri_map[ot]['platformlar'].get(kat_adi, Decimal('0')) + tutar

    odeme_gunleri = [odeme_gunleri_map[k] for k in sorted(odeme_gunleri_map.keys())]

    # Gelecek ödemeler: ödenmemiş çekler için beklenen ödeme tarihi (son_tarih + 1 ay)
    # Eğer beklenen tarih geçmişse, yarın olarak göster
    today = date.today()
    tomorrow = today + timedelta(days=1)

    def add_one_month(d):
        """Bir ay ekle (ay sonu uyumu)"""
        m = d.month + 1
        y = d.year + (m - 1) // 12
        m = ((m - 1) % 12) + 1
        import calendar as _cal
        last = _cal.monthrange(y, m)[1]
        return date(y, m, min(d.day, last))

    gelecek_map = {}
    for group in results:
        kat_adi = group[0]['label']
        for row in group[1:]:
            # Başlık satırlarını (is_total_row) atla
            if row.get('is_total_row'):
                continue
            # Zaten ödeme yapılmış satırları atla
            if row.get('odeme_tarihi'):
                continue
            row_tutar = row.get('tutar') or Decimal('0')
            if row_tutar <= Decimal('0'):
                continue

            # Beklenen ödeme tarihini hesapla: önce fatura tarihi, yoksa son_tarih kullan
            fat_tarih = row.get('fatura_tarihi')
            son_tarih = row.get('son_tarih')
            baz_tarih = fat_tarih or son_tarih

            if baz_tarih:
                beklenen = add_one_month(baz_tarih)
            else:
                beklenen = tomorrow

            # Geçmiş tarihse yarın göster
            gosterim_tarih = beklenen if beklenen > today else tomorrow
            # Ödeme tutarını katsayıyla hesapla
            beklenen_odeme = (row_tutar * coeff).quantize(Decimal('0.01'))

            gecikti = beklenen < today
            key = gosterim_tarih
            if key not in gelecek_map:
                gelecek_map[key] = {'tarih': key, 'toplam': Decimal('0'), 'platformlar': {}, 'gecikti': gecikti}
            gelecek_map[key]['toplam'] += beklenen_odeme
            gelecek_map[key]['platformlar'][kat_adi] = gelecek_map[key]['platformlar'].get(kat_adi, Decimal('0')) + beklenen_odeme
            # Eğer en az bir kalem gecikti ise tüm grubu gecikmiş işaretle
            if gecikti:
                gelecek_map[key]['gecikti'] = True


    gelecek_odeme_gunleri = [gelecek_map[k] for k in sorted(gelecek_map.keys())]

    return {
        'platforms': results,
        'stats': {
            'total_gelir': total_gelir,
            'total_donem_tutar': total_donem_tutar,
            'total_fark': total_fark,
            'kontrol_kayit': kontrol_edilen_kayit
        },
        'odeme_gunleri': odeme_gunleri,
        'gelecek_odeme_gunleri': gelecek_odeme_gunleri
    }


def get_vps_dashboard_data(db, sube_id, donem):
    """
    Calculates VPS Dashboard data based on legacy logic.
    """
    from datetime import date
    from decimal import Decimal
    from sqlalchemy import and_, or_
    import calendar
    from app.models import Calisan, Puantaj, PuantajSecimi, GelirEkstra

    # Date range
    year = 2000 + (donem // 100)
    month = donem % 100
    _, last_day = calendar.monthrange(year, month)
    
    # Güncel ay veya gelecek ay kontrolü:
    # Eğer seçili dönem günümüzün yılı ve ayı ile aynıysa (güncel ay),
    # bugünden sonraki günleri hesaba katma ve gösterme (günün tarihine kadar sınırla).
    today = date.today()
    if year == today.year and month == today.month:
        effective_days = min(today.day, last_day)
    elif (year > today.year) or (year == today.year and month > today.month):
        effective_days = 0
    else:
        effective_days = last_day

    dates = [date(year, month, d) for d in range(1, effective_days + 1)]
    
    # 1. Fetch relevant records
    first_day_dt = date(year, month, 1)
    last_day_dt = date(year, month, effective_days) if effective_days > 0 else first_day_dt
    
    calisanlar = db.query(Calisan).filter(
        Calisan.Sube_ID == sube_id,
        Calisan.Sigorta_Giris <= last_day_dt,
        or_(Calisan.Sigorta_Cikis == None, Calisan.Sigorta_Cikis >= first_day_dt)
    ).all()
    
    puantaj_records = db.query(Puantaj).filter(
        Puantaj.Sube_ID == sube_id,
        Puantaj.Tarih.between(first_day_dt, last_day_dt)
    ).all()
    
    secimler = db.query(PuantajSecimi).filter(PuantajSecimi.Aktif_Pasif == True).all()
    secim_map = {s.Secim_ID: s for s in secimler}
    
    extras = db.query(GelirEkstra).filter(
        GelirEkstra.Sube_ID == sube_id,
        GelirEkstra.Tarih.between(first_day_dt, last_day_dt)
    ).all()
    extra_map = {e.Tarih: e.Tabak_Sayisi for e in extras}
    
    calisan_tip_map = {
        c.TC_No: (getattr(c, "Calisan_Tipi", "Normal") or "Normal")
        for c in calisanlar
    }

    # 2. Daily Processing
    calisan_counts = []
    normal_calisan_counts = []
    ogrenci_calisan_counts = []

    aktif_counts = []
    normal_aktif_counts = []
    ogrenci_aktif_counts = []

    izinli_counts = []
    normal_izinli_counts = []
    ogrenci_izinli_counts = []

    puantaj_gunu_values = []
    normal_puantaj_gunu_values = []
    ogrenci_puantaj_gunu_values = []

    tabak_counts = []
    vps_values = []
    
    score_data_map = {s.Secim_ID: [0] * effective_days for s in secimler}
    score_normal_map = {s.Secim_ID: [0] * effective_days for s in secimler}
    score_ogrenci_map = {s.Secim_ID: [0] * effective_days for s in secimler}
    
    for i, d in enumerate(dates):
        # Daily Puantaj Processing
        day_puantaj = [p for p in puantaj_records if p.Tarih == d]
        cikis_tcs_today = {p.TC_No for p in day_puantaj if p.Secim_ID == 5}

        # Çalışan Sayısı ('Çıkış' olan günde veya Sigorta_Cikis tarihinde kişi sayılmaz)
        active_day_calisanlar = [
            c for c in calisanlar
            if c.Sigorta_Giris <= d
            and (c.Sigorta_Cikis == None or c.Sigorta_Cikis > d)
            and (c.TC_No not in cikis_tcs_today)
        ]
        day_normal_calisan = sum(1 for c in active_day_calisanlar if calisan_tip_map.get(c.TC_No) != 'Öğrenci')
        day_ogrenci_calisan = sum(1 for c in active_day_calisanlar if calisan_tip_map.get(c.TC_No) == 'Öğrenci')
        day_calisan_count = day_normal_calisan + day_ogrenci_calisan

        calisan_counts.append(day_calisan_count)
        normal_calisan_counts.append(day_normal_calisan)
        ogrenci_calisan_counts.append(day_ogrenci_calisan)
        
        day_aktif = 0
        day_normal_aktif = 0
        day_ogrenci_aktif = 0

        day_izinli = 0
        day_normal_izinli = 0
        day_ogrenci_izinli = 0

        day_puantaj_gunu = Decimal('0.0')
        day_normal_puantaj_gunu = Decimal('0.0')
        day_ogrenci_puantaj_gunu = Decimal('0.0')
        
        for p in day_puantaj:
            s = secim_map.get(p.Secim_ID)
            if s:
                is_ogrenci = (calisan_tip_map.get(p.TC_No) == 'Öğrenci')
                if 'Çalışma' in s.Secim:
                    day_aktif += 1
                    if is_ogrenci:
                        day_ogrenci_aktif += 1
                    else:
                        day_normal_aktif += 1
                if s.Secim == 'Haftalık İzninde Çalışma' or s.Secim_ID == 9:
                    day_izinli += 1
                    if is_ogrenci:
                        day_ogrenci_izinli += 1
                    else:
                        day_normal_izinli += 1
                
                val = Decimal(str(s.Degeri))
                day_puantaj_gunu += val
                if is_ogrenci:
                    day_ogrenci_puantaj_gunu += val
                else:
                    day_normal_puantaj_gunu += val
                
                if s.Secim_ID in score_data_map:
                    score_data_map[s.Secim_ID][i] += 1
                    if is_ogrenci:
                        score_ogrenci_map[s.Secim_ID][i] += 1
                    else:
                        score_normal_map[s.Secim_ID][i] += 1
        
        aktif_counts.append(day_aktif)
        normal_aktif_counts.append(day_normal_aktif)
        ogrenci_aktif_counts.append(day_ogrenci_aktif)

        izinli_counts.append(day_izinli)
        normal_izinli_counts.append(day_normal_izinli)
        ogrenci_izinli_counts.append(day_ogrenci_izinli)

        puantaj_gunu_values.append(float(day_puantaj_gunu))
        normal_puantaj_gunu_values.append(float(day_normal_puantaj_gunu))
        ogrenci_puantaj_gunu_values.append(float(day_ogrenci_puantaj_gunu))
        
        tabak = extra_map.get(d, 0)
        tabak_counts.append(tabak)
        
        vps = round(tabak / day_calisan_count, 2) if day_calisan_count > 0 else 0
        vps_values.append(vps)
        
    # 3. Monthly Aggregates & Stats (Hesaplamalarda güncel ay ise effective_days kullanılır)
    total_calisan = sum(calisan_counts)
    total_tabak = sum(tabak_counts)
    divisor_days = effective_days if effective_days > 0 else 1
    
    stats = {
        'calisan_ort': round(total_calisan / divisor_days, 1) if effective_days > 0 else 0.0,
        'calisan_ort_normal': round(sum(normal_calisan_counts) / divisor_days, 1) if effective_days > 0 else 0.0,
        'calisan_ort_ogrenci': round(sum(ogrenci_calisan_counts) / divisor_days, 1) if effective_days > 0 else 0.0,
        'aktif_ort': round(sum(aktif_counts) / divisor_days, 1) if effective_days > 0 else 0.0,
        'aktif_ort_normal': round(sum(normal_aktif_counts) / divisor_days, 1) if effective_days > 0 else 0.0,
        'aktif_ort_ogrenci': round(sum(ogrenci_aktif_counts) / divisor_days, 1) if effective_days > 0 else 0.0,
        'izinli_ort': round(sum(izinli_counts) / divisor_days, 1) if effective_days > 0 else 0.0,
        'izinli_ort_normal': round(sum(normal_izinli_counts) / divisor_days, 1) if effective_days > 0 else 0.0,
        'izinli_ort_ogrenci': round(sum(ogrenci_izinli_counts) / divisor_days, 1) if effective_days > 0 else 0.0,
        'ise_giren': sum(1 for c in calisanlar if c.Sigorta_Giris >= first_day_dt and c.Sigorta_Giris <= last_day_dt),
        'ise_giren_normal': sum(1 for c in calisanlar if c.Sigorta_Giris >= first_day_dt and c.Sigorta_Giris <= last_day_dt and calisan_tip_map.get(c.TC_No) != 'Öğrenci'),
        'ise_giren_ogrenci': sum(1 for c in calisanlar if c.Sigorta_Giris >= first_day_dt and c.Sigorta_Giris <= last_day_dt and calisan_tip_map.get(c.TC_No) == 'Öğrenci'),
        'isten_cikan': sum(1 for c in calisanlar if c.Sigorta_Cikis and c.Sigorta_Cikis >= first_day_dt and c.Sigorta_Cikis <= last_day_dt),
        'isten_cikan_normal': sum(1 for c in calisanlar if c.Sigorta_Cikis and c.Sigorta_Cikis >= first_day_dt and c.Sigorta_Cikis <= last_day_dt and calisan_tip_map.get(c.TC_No) != 'Öğrenci'),
        'isten_cikan_ogrenci': sum(1 for c in calisanlar if c.Sigorta_Cikis and c.Sigorta_Cikis >= first_day_dt and c.Sigorta_Cikis <= last_day_dt and calisan_tip_map.get(c.TC_No) == 'Öğrenci'),
        'total_tabak': total_tabak,
        'total_puantaj_gunu': round(float(sum(puantaj_gunu_values)), 1),
        'total_puantaj_gunu_normal': round(float(sum(normal_puantaj_gunu_values)), 1),
        'total_puantaj_gunu_ogrenci': round(float(sum(ogrenci_puantaj_gunu_values)), 1),
        'total_vps': round(total_tabak / total_calisan, 2) if total_calisan > 0 else 0.0
    }
    
    # 4. Final Data Structure
    main_rows = [
        {
            'label': 'Çalışan Ortalaması', 'data_points': calisan_counts, 'total': stats['calisan_ort'],
            'color': 'from-blue-500 to-blue-600', 'icon': 'users', 'avg': stats['calisan_ort'],
            'sub_rows': [
                {'label': 'Normal', 'data_points': normal_calisan_counts, 'total': stats['calisan_ort_normal']},
                {'label': 'Öğrenci', 'data_points': ogrenci_calisan_counts, 'total': stats['calisan_ort_ogrenci']}
            ]
        },
        {
            'label': 'Aktif Çalışan Ortalaması', 'data_points': aktif_counts, 'total': stats['aktif_ort'],
            'color': 'from-green-500 to-green-600', 'icon': 'activity', 'avg': stats['aktif_ort'],
            'sub_rows': [
                {'label': 'Normal', 'data_points': normal_aktif_counts, 'total': stats['aktif_ort_normal']},
                {'label': 'Öğrenci', 'data_points': ogrenci_aktif_counts, 'total': stats['aktif_ort_ogrenci']}
            ]
        },
        {
            'label': 'İzinli Çalışan Ortalaması', 'data_points': izinli_counts, 'total': stats['izinli_ort'],
            'color': 'from-yellow-500 to-yellow-600', 'icon': 'clock', 'avg': stats['izinli_ort'],
            'sub_rows': [
                {'label': 'Normal', 'data_points': normal_izinli_counts, 'total': stats['izinli_ort_normal']},
                {'label': 'Öğrenci', 'data_points': ogrenci_izinli_counts, 'total': stats['izinli_ort_ogrenci']}
            ]
        },
        {
            'label': 'Puantaj Günü', 'data_points': puantaj_gunu_values, 'total': stats['total_puantaj_gunu'],
            'color': 'from-purple-500 to-purple-600', 'icon': 'calendar',
            'sub_rows': [
                {'label': 'Normal', 'data_points': normal_puantaj_gunu_values, 'total': stats['total_puantaj_gunu_normal']},
                {'label': 'Öğrenci', 'data_points': ogrenci_puantaj_gunu_values, 'total': stats['total_puantaj_gunu_ogrenci']}
            ]
        },
        {'label': 'Tabak Sayısı', 'data_points': tabak_counts, 'total': stats['total_tabak'], 'color': 'from-orange-500 to-orange-600', 'icon': 'target'},
        {'label': 'VPS', 'data_points': vps_values, 'total': stats['total_vps'], 'color': 'from-indigo-500 to-indigo-600', 'icon': 'bar-chart-3'}
    ]
    
    puantaj_ozeti = []
    for s in secimler:
        puantaj_ozeti.append({
            'label': s.Secim,
            'multiplier': f"{s.Degeri:g}x",
            'counts': score_data_map[s.Secim_ID],
            'total': sum(score_data_map[s.Secim_ID]),
            'normal_total': sum(score_normal_map[s.Secim_ID]),
            'ogrenci_total': sum(score_ogrenci_map[s.Secim_ID]),
            'color': s.Renk_Kodu
        })
        
    return {
        'dates': [d.day for d in dates],
        'stats': stats,
        'main_rows': main_rows,
        'puantaj_ozeti': puantaj_ozeti,
        'days_in_month': effective_days,
        'year': year,
        'month': month
    }


# ============================================================================
# MUTABAKAT (RECONCILIATION) QUERIES
# ============================================================================

def get_mutabakatlar(
    db: Session,
    skip: int = 0,
    limit: int = 100,
    cari_id: Optional[int] = None,
    sube_id: Optional[int] = None,
    search: Optional[str] = None
) -> List[Mutabakat]:
    """Get reconciliation records with optional filtering."""
    stmt = select(Mutabakat).join(Cari, Mutabakat.Cari_ID == Cari.Cari_ID)
    
    if cari_id is not None:
        stmt = stmt.where(Mutabakat.Cari_ID == cari_id)
        
    if sube_id is not None:
        stmt = stmt.where(Mutabakat.Sube_ID == sube_id)
        
    if search:
        search_filter = f"%{search}%"
        stmt = stmt.where(Cari.Alici_Unvani.ilike(search_filter))
        
    stmt = stmt.order_by(Mutabakat.Mutabakat_Tarihi.desc())
    stmt = stmt.offset(skip).limit(limit)
    return db.scalars(stmt).all()


def create_mutabakat(
    db: Session,
    cari_id: int,
    sube_id: int,
    tarih: date,
    tutar: float
) -> Mutabakat:
    """Create a new reconciliation record."""
    new_m = Mutabakat(
        Cari_ID=cari_id,
        Sube_ID=sube_id,
        Mutabakat_Tarihi=tarih,
        Tutar=tutar
    )
    db.add(new_m)
    db.commit()
    db.refresh(new_m)
    return new_m


def update_mutabakat(
    db: Session,
    mutabakat_id: int,
    tarih: Optional[date] = None,
    tutar: Optional[float] = None
) -> Optional[Mutabakat]:
    """Update an existing reconciliation record."""
    m = db.get(Mutabakat, mutabakat_id)
    if not m:
        return None
        
    if tarih is not None:
        if isinstance(tarih, str):
            tarih = date.fromisoformat(tarih)
        m.Mutabakat_Tarihi = tarih
    if tutar is not None:
        m.Tutar = tutar
        
    db.commit()
    db.refresh(m)
    return m


def delete_mutabakat(db: Session, mutabakat_id: int) -> bool:
    """Delete a reconciliation record."""
    m = db.get(Mutabakat, mutabakat_id)
    if not m:
        return False
    db.delete(m)
    db.commit()
    return True


# ============================================================================
# MUAVIN DEFTERI (GENERAL LEDGER) QUERIES
# ============================================================================

def determine_eslesme_tur(aciklama: Optional[str]) -> Optional[str]:
    """
    Determine Eslesme_Tur based on keywords in Aciklama.
    """
    if not aciklama:
        return None
    import unicodedata
    s_clean = str(aciklama).replace('ı', 'i').replace('İ', 'i').replace('I', 'i')
    norm = unicodedata.normalize('NFD', s_clean)
    norm = ''.join(c for c in norm if unicodedata.category(c) != 'Mn').lower()
    
    if "kdv tahakkuk" in norm:
        return "KDV Tahakkuk"
    if "personel fisi" in norm or "personel" in norm:
        return "Personel Fişi"
    if "yuvarlama" in norm:
        return "Diğer"
    if "kredi kart" in norm or "kart islem" in norm:
        return "Kart İşlemleri"
    if "acilis" in norm or "aclis" in norm or "050611355906420" in norm:
        return "Açılış Fişi"
    if "7/a" in norm or "satilan ticari mal maliyeti" in norm or "hizmet uretim maliyeti" in norm or "satilan hizmet maliyeti" in norm or "smmk" in norm:
        return "Satılan Malın Maliyeti"
    if "pazarlama" in norm or "ars., pazarlama" in norm:
        return "Pazarlama"
    if "yazar kasa" in norm:
        return "Yazar Kasa"
    if "mevduat islem" in norm:
        return "Mevduat İşlemleri"
    if "transfer islem" in norm:
        return "Transfer İşlemleri"
    if "odeme islem" in norm:
        return "Ödeme İşlemleri"
    if "-diger -" in norm or "-diger-" in norm:
        return "Diğer"
    return None


_PATTERN_FATURA = None
_PATTERN_FIS = None


def _get_second_pass_patterns():
    """Compile regex patterns once for second-pass matching."""
    global _PATTERN_FATURA, _PATTERN_FIS
    if _PATTERN_FATURA is None:
        import re
        _PATTERN_FATURA = re.compile(r'^(\d{2}/\d{2}/\d{4})-([A-Za-z0-9]{16})-(.+)$')
        _PATTERN_FIS = re.compile(r'^(\d{2}/\d{2}/\d{4})-(\d{1,4})-(.+)$')
    return _PATTERN_FATURA, _PATTERN_FIS


def parse_second_pass_matching(aciklama: Optional[str]) -> Optional[dict]:
    """
    Second-pass structural parser for MuavinDefteri.Aciklama.
    Only intended for records where Eslesme_Tur is NULL.

    Supports two formats:
      Fatura: DD/MM/YYYY-<16-char alphanumeric>-<Company Name>
      Fiş:    DD/MM/YYYY-<1-4 digits>-<Company Name>

    Returns a dict with Eslesme_Tur, Referans_Tarih, Referans_No, Referans_Sirket
    or None if Aciklama does not match either format.
    """
    if not aciklama:
        return None

    pat_fatura, pat_fis = _get_second_pass_patterns()
    aciklama = aciklama.strip()

    # Try Fatura (16-char alphanumeric invoice number)
    m = pat_fatura.match(aciklama)
    if m:
        dt_str, inv_no, sirket = m.groups()
        try:
            ref_tarih = datetime.strptime(dt_str, "%d/%m/%Y").date()
            return {
                "Eslesme_Tur": "Fatura",
                "Referans_Tarih": ref_tarih,
                "Referans_No": inv_no,
                "Referans_Sirket": sirket.strip()
            }
        except ValueError:
            pass

    # Try Fiş (1-4 digit receipt number)
    m = pat_fis.match(aciklama)
    if m:
        dt_str, rec_no, sirket = m.groups()
        try:
            ref_tarih = datetime.strptime(dt_str, "%d/%m/%Y").date()
            return {
                "Eslesme_Tur": "Fiş",
                "Referans_Tarih": ref_tarih,
                "Referans_No": rec_no,
                "Referans_Sirket": sirket.strip()
            }
        except ValueError:
            pass

    return None


def create_muavin_defteri_bulk(
    db: Session,
    rows: List[dict]
) -> dict:
    """
    Bulk create or update MuavinDefteri records.
    Duplicate keys: Tarih, Tip, Fis_No, Aciklama, Borc, Alacak.
    Updates existing record if values (e.g. Bakiye, BA, Eslesme_Tur) have changed.
    Returns counts and detail lists for updated/inserted records.
    """
    inserted = 0
    updated = 0
    skipped = 0
    invalid_skipped = 0
    updated_records = []
    inserted_records = []

    if not rows:
        return {
            "inserted": 0,
            "updated": 0,
            "skipped": 0,
            "invalid_skipped": 0,
            "total": 0,
            "updated_details": [],
            "inserted_details": []
        }

    # Gather dates and fis_nos for targeted batch fetching
    dates = set()
    fis_nos = set()
    has_empty_fis = False

    for row in rows:
        t_val = row.get("Tarih")
        if isinstance(t_val, str) and t_val:
            try:
                dates.add(datetime.strptime(t_val, "%Y-%m-%d").date())
            except ValueError:
                pass
        elif isinstance(t_val, date):
            dates.add(t_val)

        f_no = str(row.get("Fis_No") or "").strip()
        if f_no:
            fis_nos.add(f_no)
        else:
            has_empty_fis = True

    existing_map = {}
    if dates:
        conditions = [MuavinDefteri.Tarih.in_(list(dates))]
        if fis_nos:
            if has_empty_fis:
                conditions.append(or_(
                    MuavinDefteri.Fis_No.in_(list(fis_nos)),
                    MuavinDefteri.Fis_No.is_(None),
                    MuavinDefteri.Fis_No == ""
                ))
            else:
                conditions.append(MuavinDefteri.Fis_No.in_(list(fis_nos)))
        elif has_empty_fis:
            conditions.append(or_(
                MuavinDefteri.Fis_No.is_(None),
                MuavinDefteri.Fis_No == ""
            ))

        stmt = select(MuavinDefteri).where(and_(*conditions))
        existing_records = db.scalars(stmt).all()
        for rec in existing_records:
            t_str = rec.Tarih.isoformat() if rec.Tarih else ""
            key = (
                t_str,
                (rec.Tip or "").strip(),
                (rec.Fis_No or "").strip(),
                (rec.Aciklama or "").strip(),
                Decimal(str(rec.Borc or 0)),
                Decimal(str(rec.Alacak or 0))
            )
            existing_map[key] = rec

    for data in rows:
        tarih_val = data.get("Tarih")
        if isinstance(tarih_val, str) and tarih_val:
            try:
                tarih_dt = datetime.strptime(tarih_val, "%Y-%m-%d").date()
            except ValueError:
                invalid_skipped += 1
                continue
        elif isinstance(tarih_val, date):
            tarih_dt = tarih_val
        else:
            invalid_skipped += 1
            continue

        tip = str(data.get("Tip") or "").strip()
        borc_raw = data.get("Borc", 0.0)
        alacak_raw = data.get("Alacak", 0.0)

        try:
            borc_dec = Decimal(str(borc_raw)) if borc_raw not in (None, "") else Decimal("0.00")
        except Exception:
            borc_dec = Decimal("0.00")

        try:
            alacak_dec = Decimal(str(alacak_raw)) if alacak_raw not in (None, "") else Decimal("0.00")
        except Exception:
            alacak_dec = Decimal("0.00")

        # Flexible Row Validation Rule:
        # Must have: valid Tarih, non-empty Tip, at least one numeric Borc or Alacak
        if not tarih_dt or not tip or (borc_dec == Decimal("0.00") and alacak_dec == Decimal("0.00") and "Borc" not in data and "Alacak" not in data):
            invalid_skipped += 1
            continue

        fis_no = str(data.get("Fis_No") or "").strip()
        aciklama = str(data.get("Aciklama") or "").strip()

        bakiye_raw = data.get("Bakiye", 0.0)
        try:
            bakiye_dec = Decimal(str(bakiye_raw)) if bakiye_raw not in (None, "") else Decimal("0.00")
        except Exception:
            bakiye_dec = Decimal("0.00")

        ba_val = str(data.get("BA") or "").strip().upper()
        if not ba_val:
            ba_val = "B" if borc_dec >= alacak_dec else "A"

        # First pass: keyword-based matching
        eslesme_tur = determine_eslesme_tur(aciklama)

        # Second pass: structural regex matching (only when first pass found nothing)
        second_pass = None
        if not eslesme_tur:
            second_pass = parse_second_pass_matching(aciklama)
            if second_pass:
                eslesme_tur = second_pass["Eslesme_Tur"]

        key = (
            tarih_dt.isoformat(),
            tip,
            fis_no,
            aciklama,
            borc_dec,
            alacak_dec
        )

        item_detail = {
            "Tarih": tarih_dt.isoformat(),
            "Tip": tip,
            "Fis_No": fis_no,
            "Aciklama": aciklama,
            "Borc": float(borc_dec),
            "Alacak": float(alacak_dec),
            "Bakiye": float(bakiye_dec),
            "BA": ba_val,
            "Eslesme_Tur": eslesme_tur or "",
            "Referans_Tarih": second_pass["Referans_Tarih"].isoformat() if second_pass else "",
            "Referans_No": second_pass["Referans_No"] if second_pass else "",
            "Referans_Sirket": second_pass["Referans_Sirket"] if second_pass else ""
        }

        if key in existing_map:
            rec = existing_map[key]
            # Check if any values changed
            changed = (
                rec.Bakiye != bakiye_dec
                or rec.BA != ba_val
                or (eslesme_tur and rec.Eslesme_Tur != eslesme_tur)
                or (second_pass and rec.Referans_No != second_pass["Referans_No"])
            )
            if changed:
                rec.Bakiye = bakiye_dec
                rec.BA = ba_val
                if eslesme_tur:
                    rec.Eslesme_Tur = eslesme_tur
                if second_pass:
                    rec.Referans_Tarih = second_pass["Referans_Tarih"]
                    rec.Referans_No = second_pass["Referans_No"]
                    rec.Referans_Sirket = second_pass["Referans_Sirket"]
                updated += 1
                updated_records.append(item_detail)
            else:
                skipped += 1  # Duplicate skipped
        else:
            new_rec = MuavinDefteri(
                Tarih=tarih_dt,
                Tip=tip,
                Fis_No=fis_no,
                Aciklama=aciklama,
                Borc=borc_dec,
                Alacak=alacak_dec,
                Bakiye=bakiye_dec,
                BA=ba_val,
                Eslesme_Tur=eslesme_tur,
                Eslesme_Gerekli=True,
                Referans_Tarih=second_pass["Referans_Tarih"] if second_pass else None,
                Referans_No=second_pass["Referans_No"] if second_pass else None,
                Referans_Sirket=second_pass["Referans_Sirket"] if second_pass else None
            )
            db.add(new_rec)
            existing_map[key] = new_rec
            inserted += 1
            inserted_records.append(item_detail)

    db.commit()
    return {
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "invalid_skipped": invalid_skipped,
        "total": len(rows),
        "updated_details": updated_records,
        "inserted_details": inserted_records
    }


# ============================================================================
# MUAVIN DEFTERI ESLESME QUERIES
# ============================================================================

def get_muavin_eslesme_donemleri(db: Session) -> List[str]:
    """Get available periods (YYYYMM) from Muavin_Defteri."""
    from sqlalchemy import text
    sql = text("""
        SELECT DISTINCT DATE_FORMAT(Tarih, '%Y%m') AS Donem
        FROM Muavin_Defteri
        WHERE Tarih IS NOT NULL
        ORDER BY Donem DESC
    """)
    rows = db.execute(sql).fetchall()
    return [str(r._mapping['Donem']) for r in rows if r._mapping['Donem']]


def get_muavin_eslesme_records(
    db: Session,
    donem: int,
    eslesme_tur: Optional[str] = None,
    status: Optional[str] = None
) -> List[dict]:
    """
    Get Muavin_Defteri records for a selected period (YYYYMM) with filters.
    Exempt records (Eslesme_Gerekli == 0) are always sorted at the very bottom!
    Optimized with direct column selection for fast transfer on remote databases.
    """
    import calendar
    from sqlalchemy import case
    donem_str = str(donem)
    year = int(donem_str[:4])
    month = int(donem_str[4:])
    start_date = date(year, month, 1)
    last_day = calendar.monthrange(year, month)[1]
    end_date = date(year, month, last_day)

    stmt = select(
        MuavinDefteri.ID,
        MuavinDefteri.Tarih,
        MuavinDefteri.Tip,
        MuavinDefteri.Fis_No,
        MuavinDefteri.Aciklama,
        MuavinDefteri.Borc,
        MuavinDefteri.Alacak,
        MuavinDefteri.Bakiye,
        MuavinDefteri.BA,
        MuavinDefteri.Eslesme_Tur,
        MuavinDefteri.Eslesme_Gerekli,
        MuavinDefteri.Referans_Tur,
        MuavinDefteri.Referans_No,
        MuavinDefteri.Referans_Tarih,
        MuavinDefteri.Referans_Sirket,
        MuavinDefteri.Referans_Tutar,
        MuavinDefteri.Eslendi
    ).where(
        MuavinDefteri.Tarih >= start_date,
        MuavinDefteri.Tarih <= end_date
    )

    if eslesme_tur:
        stmt = stmt.where(MuavinDefteri.Eslesme_Tur == eslesme_tur)

    if status == 'eslesdi':
        stmt = stmt.where(MuavinDefteri.Eslendi == True, MuavinDefteri.Eslesme_Gerekli == True)
    elif status == 'eslesmedi':
        stmt = stmt.where(MuavinDefteri.Eslendi == False, MuavinDefteri.Eslesme_Gerekli == True)
    elif status == 'muaf':
        stmt = stmt.where(MuavinDefteri.Eslesme_Gerekli == False)

    # Order exempt records at the very bottom
    stmt = stmt.order_by(
        case((MuavinDefteri.Eslesme_Gerekli == False, 1), else_=0).asc(),
        MuavinDefteri.Tarih.asc(),
        MuavinDefteri.ID.asc()
    )

    rows = db.execute(stmt).fetchall()
    result = []
    for r in rows:
        eslesme_gerekli = bool(r[10])
        eslendi = bool(r[16])
        result.append({
            "ID": r[0],
            "Tarih": r[1].isoformat() if r[1] else "",
            "Tip": r[2],
            "Fis_No": r[3],
            "Aciklama": r[4],
            "Borc": float(r[5] or 0.0),
            "Alacak": float(r[6] or 0.0),
            "Bakiye": float(r[7] or 0.0),
            "BA": r[8],
            "Eslesme_Tur": r[9],
            "Eslesme_Gerekli": eslesme_gerekli,
            "Referans_Tur": r[11],
            "Referans_No": r[12],
            "Referans_Tarih": r[13].isoformat() if r[13] else "",
            "Referans_Sirket": r[14],
            "Referans_Tutar": float(r[15]) if r[15] is not None else None,
            "Eslendi": eslendi,
            "Status": "Muaf" if not eslesme_gerekli else ("Eşleşti" if eslendi else "Eşleşmedi")
        })
    return result


def auto_match_muavin_defteri(db: Session, donem: int) -> dict:
    """
    Automated matching process for a selected period.
    Matches Eslesme_Tur = 'Fatura' with e_Fatura and 'Fiş' with Diger_Harcama.
    Optimized with batch pre-fetching and in-memory indexing for remote/slow databases.
    """
    import calendar
    donem_str = str(donem)
    if len(donem_str) == 6:
        year = int(donem_str[:4])
        month = int(donem_str[4:])
        yymm_donem = int(donem_str[2:])
    else:
        year = 2000 + int(donem_str[:2])
        month = int(donem_str[2:])
        yymm_donem = int(donem_str)

    start_date = date(year, month, 1)
    last_day = calendar.monthrange(year, month)[1]
    end_date = date(year, month, last_day)

    # 1. Fetch Muavin_Defteri records for the period
    stmt_muavin = select(MuavinDefteri).where(
        MuavinDefteri.Tarih >= start_date,
        MuavinDefteri.Tarih <= end_date
    )
    muavin_recs = db.scalars(stmt_muavin).all()

    # Collect all Referans_No from muavin records to include cross-period matching candidates
    all_needed_ref_nos = {r.Referans_No.strip() for r in muavin_recs if r.Referans_No and r.Referans_No.strip()}

    # 2. Fetch e_Fatura candidates: Include current period candidates + any cross-period candidates matching needed Referans_No
    ef_conditions = [EFatura.Donem == yymm_donem]
    if all_needed_ref_nos:
        ef_conditions.append(EFatura.Fatura_Numarasi.in_(all_needed_ref_nos))

    stmt_ef = select(EFatura).outerjoin(Kategori, EFatura.Kategori_ID == Kategori.Kategori_ID).where(
        or_(*ef_conditions),
        or_(Kategori.Kategori_Adi.is_(None), Kategori.Kategori_Adi.notin_(('İptal Fatura', 'Bilgi')))
    )
    ef_candidates_raw = db.scalars(stmt_ef).all()
    ef_no_to_id = {ef.Fatura_Numarasi.strip(): ef.Fatura_ID for ef in ef_candidates_raw if ef.Fatura_Numarasi}

    # 3. Fetch Diger_Harcama candidates: Include current period candidates + any cross-period candidates matching needed Referans_No
    dh_conditions = [DigerHarcama.Donem == yymm_donem]
    if all_needed_ref_nos:
        dh_conditions.append(DigerHarcama.Belge_Numarasi.in_(all_needed_ref_nos))

    stmt_dh = select(DigerHarcama).outerjoin(Kategori, DigerHarcama.Kategori_ID == Kategori.Kategori_ID).where(
        or_(*dh_conditions),
        or_(Kategori.Kategori_Adi.is_(None), Kategori.Kategori_Adi != 'Harcama e-Fatura')
    )
    dh_candidates_raw = db.scalars(stmt_dh).all()
    dh_no_to_id = {dh.Belge_Numarasi.strip(): dh.Harcama_ID for dh in dh_candidates_raw if dh.Belge_Numarasi}

    total_count = len(muavin_recs)
    already_matched_count = 0
    exempt_count = 0
    ignored_count = 0
    matched_count = 0
    unmatched_count = 0
    failed_count = 0

    to_match = []
    used_efatura_ids = set()
    used_diger_harcama_ids = set()

    for r in muavin_recs:
        if not r.Eslesme_Gerekli:
            exempt_count += 1
            continue
        if r.Eslendi:
            already_matched_count += 1
            # Reserve existing references via in-memory lookup (avoids N queries)
            if r.Referans_Tur == 'Fatura' and r.Referans_No:
                ef_id = ef_no_to_id.get(r.Referans_No.strip())
                if ef_id:
                    used_efatura_ids.add(ef_id)
            elif r.Referans_Tur == 'Fiş' and r.Referans_No:
                dh_id = dh_no_to_id.get(r.Referans_No.strip())
                if dh_id:
                    used_diger_harcama_ids.add(dh_id)
            continue
        if r.Eslesme_Tur not in ('Fatura', 'Fiş'):
            ignored_count += 1
            continue
        to_match.append(r)

    # Exclude split sub-invoices (child invoices where Fatura_Numarasi contains dash suffix of a parent invoice)
    parent_numbers = {ef.Fatura_Numarasi for ef in ef_candidates_raw if ef.Kategori_ID == 88}
    ef_candidates = []
    for ef in ef_candidates_raw:
        if ef.Fatura_ID in used_efatura_ids:
            continue
        is_child = False
        if '-' in ef.Fatura_Numarasi:
            prefix = ef.Fatura_Numarasi.rsplit('-', 1)[0]
            if prefix in parent_numbers:
                is_child = True
        if not is_child:
            ef_candidates.append(ef)

    dh_candidates = [dh for dh in dh_candidates_raw if dh.Harcama_ID not in used_diger_harcama_ids]

    # Index candidates in memory for O(1) matching
    ef_by_num = defaultdict(list)
    for ef in ef_candidates:
        if ef.Fatura_Numarasi:
            ef_by_num[ef.Fatura_Numarasi.strip()].append(ef)

    dh_by_num = defaultdict(list)
    for dh in dh_candidates:
        if dh.Belge_Numarasi:
            dh_by_num[dh.Belge_Numarasi.strip()].append(dh)

    # 4. Perform Matching
    for rec in to_match:
        try:
            matched = False
            ref_no_clean = (rec.Referans_No or "").strip()

            if rec.Eslesme_Tur == 'Fatura':
                is_giden = (rec.Borc or Decimal(0)) > Decimal(0)
                target_tutar = Decimal(str(rec.Borc)) if is_giden else Decimal(str(rec.Alacak))

                matches = []
                cands = ef_by_num.get(ref_no_clean, [])
                for ef in cands:
                    if ef.Fatura_ID in used_efatura_ids:
                        continue
                    if bool(ef.Giden_Fatura) == is_giden and Decimal(str(ef.Tutar)) == target_tutar:
                        matches.append(ef)

                if len(matches) == 1:
                    ef_match = matches[0]
                    rec.Referans_Tur = 'Fatura'
                    rec.Referans_No = ef_match.Fatura_Numarasi
                    rec.Referans_Tarih = ef_match.Fatura_Tarihi
                    rec.Referans_Sirket = ef_match.Alici_Unvani
                    rec.Referans_Tutar = ef_match.Tutar
                    rec.Eslendi = True
                    used_efatura_ids.add(ef_match.Fatura_ID)
                    matched_count += 1
                    matched = True

            elif rec.Eslesme_Tur == 'Fiş':
                target_tutar = Decimal(str(rec.Borc)) if (rec.Borc or Decimal(0)) > Decimal(0) else Decimal(str(rec.Alacak))
                matches = []
                cands = dh_by_num.get(ref_no_clean, [])
                for dh in cands:
                    if dh.Harcama_ID in used_diger_harcama_ids:
                        continue
                    if Decimal(str(dh.Tutar)) == target_tutar:
                        if dh.Belge_Tarihi == rec.Tarih or dh.Belge_Tarihi == rec.Referans_Tarih:
                            matches.append(dh)

                if len(matches) == 1:
                    dh_match = matches[0]
                    rec.Referans_Tur = 'Fiş'
                    rec.Referans_No = dh_match.Belge_Numarasi
                    rec.Referans_Tarih = dh_match.Belge_Tarihi
                    rec.Referans_Sirket = dh_match.Alici_Adi
                    rec.Referans_Tutar = dh_match.Tutar
                    rec.Eslendi = True
                    used_diger_harcama_ids.add(dh_match.Harcama_ID)
                    matched_count += 1
                    matched = True

            if not matched:
                unmatched_count += 1

        except Exception as e:
            failed_count += 1
            print(f"Error auto-matching record {rec.ID}: {e}")

    # 5. Populate Muavin_Eslesmeyenler with source records (e_Fatura & Diger_Harcama) NOT matched in Muavin_Defteri
    # Pre-fetch existing reference numbers in 1 query to avoid N queries
    existing_es_refs = set(
        db.scalars(
            select(MuavinEslesmeyenler.Referans_No)
            .where(MuavinEslesmeyenler.Referans_No.is_not(None))
        ).all()
    )
    new_es_list = []

    # Unmatched e_Fatura
    for ef in ef_candidates:
        if ef.Fatura_ID not in used_efatura_ids:
            unmatched_count += 1
            ref_no_val = (ef.Fatura_Numarasi or "")[:30]
            if ref_no_val and ref_no_val not in existing_es_refs:
                existing_es_refs.add(ref_no_val)
                new_es = MuavinEslesmeyenler(
                    Eslesme_Tur='Fatura',
                    Referans_No=ref_no_val,
                    Referans_Tarih=ef.Fatura_Tarihi,
                    Referans_Tutar=ef.Tutar,
                    Durum='Açık',
                    Aciklama=(ef.Alici_Unvani or "")[:50],
                    Kayit_Tarih=datetime.now()
                )
                new_es_list.append(new_es)

    # Unmatched Diger_Harcama
    for dh in dh_candidates:
        if dh.Harcama_ID not in used_diger_harcama_ids:
            unmatched_count += 1
            ref_no_val = (dh.Belge_Numarasi or "")[:30]
            if ref_no_val and ref_no_val not in existing_es_refs:
                existing_es_refs.add(ref_no_val)
                new_es = MuavinEslesmeyenler(
                    Eslesme_Tur='Fiş',
                    Referans_No=ref_no_val,
                    Referans_Tarih=dh.Belge_Tarihi,
                    Referans_Tutar=dh.Tutar,
                    Durum='Açık',
                    Aciklama=(dh.Alici_Adi or "")[:50],
                    Kayit_Tarih=datetime.now()
                )
                new_es_list.append(new_es)

    if new_es_list:
        db.add_all(new_es_list)

    db.commit()
    return {
        "total": total_count,
        "matched": matched_count,
        "already_matched": already_matched_count,
        "unmatched": unmatched_count,
        "exempt": exempt_count,
        "ignored": ignored_count,
        "failed": failed_count
    }


def get_muavin_eslesme_candidates(
    db: Session,
    muavin_id: int,
    donem: Optional[int] = None,
    source_type: Optional[str] = None
) -> dict:
    """Get candidate source records (e_Fatura or Diger_Harcama) for manual matching."""
    from sqlalchemy import or_
    stmt = select(MuavinDefteri).where(MuavinDefteri.ID == muavin_id)
    rec = db.scalar(stmt)
    if not rec:
        return {"candidates": [], "muavin": None}

    # Determine period filter
    yymm_donem = None
    if donem is not None:
        donem_str = str(donem).strip().lower()
        if donem_str not in ('0', 'all', '', 'none'):
            if len(donem_str) == 6:
                yymm_donem = int(donem_str[2:])
            else:
                yymm_donem = int(donem_str)
    elif rec.Tarih:
        yymm_donem = int(rec.Tarih.strftime("%y%m"))

    # Target source types to include
    target_types = []
    if source_type in ('Fatura', 'Fiş'):
        target_types = [source_type]
    elif rec.Eslesme_Tur in ('Fatura', 'Fiş'):
        target_types = [rec.Eslesme_Tur]
    else:
        target_types = ['Fatura', 'Fiş']

    candidates = []
    ref_no_clean = (rec.Referans_No or "").strip()

    if 'Fatura' in target_types:
        stmt_ef = select(EFatura).outerjoin(Kategori, EFatura.Kategori_ID == Kategori.Kategori_ID)
        if yymm_donem:
            if ref_no_clean:
                stmt_ef = stmt_ef.where(or_(EFatura.Donem == yymm_donem, EFatura.Fatura_Numarasi == ref_no_clean))
            else:
                stmt_ef = stmt_ef.where(EFatura.Donem == yymm_donem)
        stmt_ef = stmt_ef.where(
            or_(Kategori.Kategori_Adi.is_(None), Kategori.Kategori_Adi.notin_(('İptal Fatura', 'Bilgi')))
        ).order_by(EFatura.Fatura_Tarihi.desc())
        if yymm_donem:
            stmt_ef = stmt_ef.limit(2000)
        ef_list = db.scalars(stmt_ef).all()
        for ef in ef_list:
            candidates.append({
                "Source_Type": "Fatura",
                "Source_ID": ef.Fatura_ID,
                "Belge_No": ef.Fatura_Numarasi or "",
                "Tarih": ef.Fatura_Tarihi.isoformat() if ef.Fatura_Tarihi else "",
                "Unvan": ef.Alici_Unvani or "",
                "Tutar": float(ef.Tutar) if ef.Tutar is not None else 0.0,
                "Giden_Fatura": bool(ef.Giden_Fatura)
            })

    if 'Fiş' in target_types:
        stmt_dh = select(DigerHarcama).outerjoin(Kategori, DigerHarcama.Kategori_ID == Kategori.Kategori_ID)
        if yymm_donem:
            if ref_no_clean:
                stmt_dh = stmt_dh.where(or_(DigerHarcama.Donem == yymm_donem, DigerHarcama.Belge_Numarasi == ref_no_clean))
            else:
                stmt_dh = stmt_dh.where(DigerHarcama.Donem == yymm_donem)
        stmt_dh = stmt_dh.where(
            or_(Kategori.Kategori_Adi.is_(None), Kategori.Kategori_Adi != 'Harcama e-Fatura')
        ).order_by(DigerHarcama.Belge_Tarihi.desc())
        if yymm_donem:
            stmt_dh = stmt_dh.limit(2000)
        dh_list = db.scalars(stmt_dh).all()
        for dh in dh_list:
            candidates.append({
                "Source_Type": "Fiş",
                "Source_ID": dh.Harcama_ID,
                "Belge_No": dh.Belge_Numarasi or "",
                "Tarih": dh.Belge_Tarihi.isoformat() if dh.Belge_Tarihi else "",
                "Unvan": dh.Alici_Adi or "",
                "Tutar": float(dh.Tutar) if dh.Tutar is not None else 0.0,
                "Giden_Fatura": False
            })

    # Sort all candidates by date desc
    candidates.sort(key=lambda c: c["Tarih"], reverse=True)

    muavin_info = {
        "ID": rec.ID,
        "Tarih": rec.Tarih.isoformat() if rec.Tarih else "",
        "Tip": rec.Tip,
        "Fis_No": rec.Fis_No,
        "Aciklama": rec.Aciklama,
        "Borc": float(rec.Borc or 0.0),
        "Alacak": float(rec.Alacak or 0.0),
        "Eslesme_Tur": rec.Eslesme_Tur,
        "Referans_No": rec.Referans_No
    }
    return {"candidates": candidates, "muavin": muavin_info}


def manual_match_muavin_defteri(db: Session, muavin_id: int, source_type: str, source_id: int) -> Optional[dict]:
    """Manually match a Muavin_Defteri record with a source record (Fatura or Fiş)."""
    stmt = select(MuavinDefteri).where(MuavinDefteri.ID == muavin_id)
    rec = db.scalar(stmt)
    if not rec:
        return None

    if source_type == 'Fatura':
        stmt_ef = select(EFatura).where(EFatura.Fatura_ID == source_id)
        ef = db.scalar(stmt_ef)
        if not ef:
            return None
        rec.Referans_Tur = 'Fatura'
        rec.Referans_No = ef.Fatura_Numarasi
        rec.Referans_Tarih = ef.Fatura_Tarihi
        rec.Referans_Sirket = ef.Alici_Unvani
        rec.Referans_Tutar = ef.Tutar
        rec.Eslendi = True
    elif source_type == 'Fiş':
        stmt_dh = select(DigerHarcama).where(DigerHarcama.Harcama_ID == source_id)
        dh = db.scalar(stmt_dh)
        if not dh:
            return None
        rec.Referans_Tur = 'Fiş'
        rec.Referans_No = dh.Belge_Numarasi
        rec.Referans_Tarih = dh.Belge_Tarihi
        rec.Referans_Sirket = dh.Alici_Adi
        rec.Referans_Tutar = dh.Tutar
        rec.Eslendi = True

    # Close matching record in Muavin_Eslesmeyenler if exists
    if rec.Referans_No:
        stmt_es = select(MuavinEslesmeyenler).where(
            MuavinEslesmeyenler.Referans_No == rec.Referans_No[:30],
            MuavinEslesmeyenler.Durum == 'Açık'
        )
        es_rec = db.scalar(stmt_es)
        if es_rec:
            es_rec.Durum = 'Kapalı'

    db.commit()
    return {
        "ID": rec.ID,
        "Referans_Tur": rec.Referans_Tur,
        "Referans_No": rec.Referans_No,
        "Referans_Tarih": rec.Referans_Tarih.isoformat() if rec.Referans_Tarih else "",
        "Referans_Sirket": rec.Referans_Sirket,
        "Referans_Tutar": float(rec.Referans_Tutar) if rec.Referans_Tutar is not None else None,
        "Eslendi": True,
        "Status": "Eşleşti"
    }


def unmatch_muavin_defteri(db: Session, muavin_id: int) -> bool:
    """Clear match references for a Muavin_Defteri record."""
    stmt = select(MuavinDefteri).where(MuavinDefteri.ID == muavin_id)
    rec = db.scalar(stmt)
    if not rec:
        return False

    rec.Eslendi = False
    rec.Referans_Tur = None
    rec.Referans_No = None
    rec.Referans_Tarih = None
    rec.Referans_Sirket = None
    rec.Referans_Tutar = None

    db.commit()
    return True


def exempt_muavin_defteri(db: Session, muavin_id: int) -> bool:
    """Set Eslesme_Gerekli = 0 (Muaf et) and set status = 'Kapalı' in Muavin_Eslesmeyenler."""
    stmt = select(MuavinDefteri).where(MuavinDefteri.ID == muavin_id)
    rec = db.scalar(stmt)
    if not rec:
        return False

    rec.Eslesme_Gerekli = False
    if rec.Referans_No:
        ref_val = rec.Referans_No[:30]
        stmt_es = select(MuavinEslesmeyenler).where(
            MuavinEslesmeyenler.Referans_No == ref_val,
            MuavinEslesmeyenler.Durum == 'Açık'
        )
        es_rec = db.scalar(stmt_es)
        if es_rec:
            es_rec.Durum = 'Kapalı'

    db.commit()
    return True


def unexempt_muavin_defteri(db: Session, muavin_id: int) -> bool:
    """Set Eslesme_Gerekli = 1 (Muaflıktan Çıkar) and set status = 'Açık' in Muavin_Eslesmeyenler."""
    stmt = select(MuavinDefteri).where(MuavinDefteri.ID == muavin_id)
    rec = db.scalar(stmt)
    if not rec:
        return False

    rec.Eslesme_Gerekli = True
    if rec.Referans_No:
        ref_val = rec.Referans_No[:30]
        stmt_es = select(MuavinEslesmeyenler).where(
            MuavinEslesmeyenler.Referans_No == ref_val,
            MuavinEslesmeyenler.Durum == 'Kapalı'
        )
        es_rec = db.scalar(stmt_es)
        if es_rec:
            es_rec.Durum = 'Açık'

    db.commit()
    return True


def update_muavin_eslesme_tur(db: Session, muavin_id: int, eslesme_tur: Optional[str]) -> bool:
    """Update Eslesme_Tur for a Muavin_Defteri record."""
    stmt = select(MuavinDefteri).where(MuavinDefteri.ID == muavin_id)
    rec = db.scalar(stmt)
    if not rec:
        return False

    rec.Eslesme_Tur = eslesme_tur.strip() if eslesme_tur and eslesme_tur.strip() else None
    db.commit()
    return True


def get_muavin_eslesme_turleri(db: Session) -> List[str]:
    """Get all distinct Eslesme_Tur values from Muavin_Defteri merged with defaults."""
    default_turler = [
        "Mevduat İşlemleri",
        "Yazar Kasa",
        "Transfer İşlemleri",
        "Fatura",
        "Fiş",
        "Kart İşlemleri",
        "Ödeme İşlemleri",
        "Pazarlama",
        "Satılan Malın Maliyeti",
        "Açılış Fişi",
        "Personel Fişi",
        "KDV Tahakkuk",
        "Diğer"
    ]
    stmt = select(distinct(MuavinDefteri.Eslesme_Tur)).where(MuavinDefteri.Eslesme_Tur.isnot(None))
    db_turler = db.execute(stmt).scalars().all()
    turler_set = set()
    result = []
    for t in default_turler:
        if t and t not in turler_set:
            turler_set.add(t)
            result.append(t)
    for t in db_turler:
        if t and t.strip() and t.strip() not in turler_set:
            turler_set.add(t.strip())
            result.append(t.strip())
    return result


def bulk_exempt_borc_positive(db: Session, donem: int, eslesme_tur: Optional[str] = None) -> dict:
    """
    Bulk-exempt all Muavin_Defteri records where Borc > 0.
    Executes in a single bulk update query for high speed on remote databases.
    """
    import calendar
    donem_str = str(donem)
    if len(donem_str) == 6:
        year = int(donem_str[:4])
        month = int(donem_str[4:])
    else:
        year = 2000 + int(donem_str[:2])
        month = int(donem_str[2:])

    start_date = date(year, month, 1)
    last_day = calendar.monthrange(year, month)[1]
    end_date = date(year, month, last_day)

    conditions = [
        MuavinDefteri.Tarih >= start_date,
        MuavinDefteri.Tarih <= end_date,
        MuavinDefteri.Borc > 0,
        MuavinDefteri.Eslendi == False,
        MuavinDefteri.Eslesme_Gerekli == True
    ]
    if eslesme_tur:
        conditions.append(MuavinDefteri.Eslesme_Tur == eslesme_tur)

    # 1. Fetch matching Referans_No list for Muavin_Eslesmeyenler closure
    ref_stmt = select(MuavinDefteri.Referans_No).where(
        and_(*conditions),
        MuavinDefteri.Referans_No.is_not(None)
    )
    ref_nos = [r for r in db.scalars(ref_stmt).all() if r and r.strip()]

    # 2. Bulk UPDATE Muavin_Defteri in 1 single statement
    upd_stmt = update(MuavinDefteri).where(and_(*conditions)).values(Eslesme_Gerekli=False)
    res = db.execute(upd_stmt)
    affected = res.rowcount

    # 3. Close open Muavin_Eslesmeyenler in chunks
    if ref_nos:
        clean_refs = list({r[:30] for r in ref_nos})
        for i in range(0, len(clean_refs), 500):
            chunk = clean_refs[i:i + 500]
            db.execute(
                update(MuavinEslesmeyenler)
                .where(
                    MuavinEslesmeyenler.Referans_No.in_(chunk),
                    MuavinEslesmeyenler.Durum == 'Açık'
                )
                .values(Durum='Kapalı')
            )

    db.commit()
    return {"affected": affected}


def bulk_exempt_by_tur(db: Session, donem: int, eslesme_turleri: List[str]) -> dict:
    """
    Bulk-exempt all Muavin_Defteri records for the given period (YYYYMM)
    where Eslesme_Tur is in eslesme_turleri.
    Executes in a single bulk update query for high speed on remote databases.
    """
    import calendar

    donem_str = str(donem)
    if len(donem_str) == 6:
        year = int(donem_str[:4])
        month = int(donem_str[4:])
    else:
        year = 2000 + int(donem_str[:2])
        month = int(donem_str[2:])

    start_date = date(year, month, 1)
    last_day = calendar.monthrange(year, month)[1]
    end_date = date(year, month, last_day)

    if not eslesme_turleri:
        return {"affected": 0, "types": []}

    types_clean = [t.strip() for t in eslesme_turleri if t and t.strip()]
    if not types_clean:
        return {"affected": 0, "types": []}

    tur_conditions = [MuavinDefteri.Eslesme_Tur.in_(types_clean)]
    if "Diğer" in types_clean:
        tur_conditions.append(MuavinDefteri.Eslesme_Tur.is_(None))
        tur_conditions.append(MuavinDefteri.Eslesme_Tur == "")

    base_conditions = [
        MuavinDefteri.Tarih >= start_date,
        MuavinDefteri.Tarih <= end_date,
        MuavinDefteri.Eslesme_Gerekli == True,
        or_(*tur_conditions)
    ]

    # 1. Fetch matching Referans_No list for Muavin_Eslesmeyenler closure
    ref_stmt = select(MuavinDefteri.Referans_No).where(
        and_(*base_conditions),
        MuavinDefteri.Referans_No.is_not(None)
    )
    ref_nos = [r for r in db.scalars(ref_stmt).all() if r and r.strip()]

    # 2. Bulk UPDATE Muavin_Defteri in 1 single statement
    upd_stmt = update(MuavinDefteri).where(and_(*base_conditions)).values(Eslesme_Gerekli=False)
    res = db.execute(upd_stmt)
    affected = res.rowcount

    # 3. Close open Muavin_Eslesmeyenler in chunks
    if ref_nos:
        clean_refs = list({r[:30] for r in ref_nos})
        for i in range(0, len(clean_refs), 500):
            chunk = clean_refs[i:i + 500]
            db.execute(
                update(MuavinEslesmeyenler)
                .where(
                    MuavinEslesmeyenler.Referans_No.in_(chunk),
                    MuavinEslesmeyenler.Durum == 'Açık'
                )
                .values(Durum='Kapalı')
            )

    db.commit()
    return {"affected": affected, "types": types_clean}


def bulk_unexempt_by_tur(db: Session, donem: int, eslesme_turleri: List[str]) -> dict:
    """
    Reverse bulk-exempt for the given period and list of eslesme_turleri.
    Executes in a single bulk update query for high speed on remote databases.
    """
    import calendar

    donem_str = str(donem)
    if len(donem_str) == 6:
        year = int(donem_str[:4])
        month = int(donem_str[4:])
    else:
        year = 2000 + int(donem_str[:2])
        month = int(donem_str[2:])

    start_date = date(year, month, 1)
    last_day = calendar.monthrange(year, month)[1]
    end_date = date(year, month, last_day)

    if not eslesme_turleri:
        return {"affected": 0, "types": []}

    types_clean = [t.strip() for t in eslesme_turleri if t and t.strip()]
    if not types_clean:
        return {"affected": 0, "types": []}

    tur_conditions = [MuavinDefteri.Eslesme_Tur.in_(types_clean)]
    if "Diğer" in types_clean:
        tur_conditions.append(MuavinDefteri.Eslesme_Tur.is_(None))
        tur_conditions.append(MuavinDefteri.Eslesme_Tur == "")

    base_conditions = [
        MuavinDefteri.Tarih >= start_date,
        MuavinDefteri.Tarih <= end_date,
        MuavinDefteri.Eslesme_Gerekli == False,
        or_(*tur_conditions)
    ]

    # 1. Fetch matching Referans_No list for Muavin_Eslesmeyenler reopening
    ref_stmt = select(MuavinDefteri.Referans_No).where(
        and_(*base_conditions),
        MuavinDefteri.Referans_No.is_not(None)
    )
    ref_nos = [r for r in db.scalars(ref_stmt).all() if r and r.strip()]

    # 2. Bulk UPDATE Muavin_Defteri in 1 single statement
    upd_stmt = update(MuavinDefteri).where(and_(*base_conditions)).values(Eslesme_Gerekli=True)
    res = db.execute(upd_stmt)
    affected = res.rowcount

    # 3. Re-open matching Muavin_Eslesmeyenler in chunks
    if ref_nos:
        clean_refs = list({r[:30] for r in ref_nos})
        for i in range(0, len(clean_refs), 500):
            chunk = clean_refs[i:i + 500]
            db.execute(
                update(MuavinEslesmeyenler)
                .where(
                    MuavinEslesmeyenler.Referans_No.in_(chunk),
                    MuavinEslesmeyenler.Durum == 'Kapalı'
                )
                .values(Durum='Açık')
            )

    db.commit()
    return {"affected": affected, "types": types_clean}


def exempt_reverse_matching_records(db: Session, donem: int) -> dict:
    """
    Find matched records in Muavin_Defteri for a period, group other records with the same Referans_No.
    If the matched record has Borc > 0, sum Alacak of unmatched same-Referans_No records.
    If matched record has Alacak > 0, sum Borc of unmatched same-Referans_No records.
    If the sum equals the matched record amount (within 1000 TL), mark those unmatched opposite records as Eslesme_Gerekli = False.
    Optimized with column pre-fetching, safe decimal conversion, and single batch UPDATE.
    """
    import calendar
    donem_str = str(donem)
    if len(donem_str) == 6:
        year = int(donem_str[:4])
        month = int(donem_str[4:])
    else:
        year = 2000 + int(donem_str[:2])
        month = int(donem_str[2:])

    start_date = date(year, month, 1)
    last_day = calendar.monthrange(year, month)[1]
    end_date = date(year, month, last_day)

    # 1. Fetch matched records for the period with Referans_No (column select for speed)
    stmt_matched = select(
        MuavinDefteri.ID,
        MuavinDefteri.Referans_No,
        MuavinDefteri.Borc,
        MuavinDefteri.Alacak
    ).where(
        MuavinDefteri.Tarih >= start_date,
        MuavinDefteri.Tarih <= end_date,
        MuavinDefteri.Eslendi == True,
        MuavinDefteri.Referans_No.is_not(None)
    )
    matched_recs = db.execute(stmt_matched).all()
    if not matched_recs:
        return {"affected": 0, "groups": 0}

    # 2. Fetch all candidate opposite records in 1 query
    stmt_opp = select(
        MuavinDefteri.ID,
        MuavinDefteri.Referans_No,
        MuavinDefteri.Borc,
        MuavinDefteri.Alacak
    ).where(
        MuavinDefteri.Tarih >= start_date,
        MuavinDefteri.Tarih <= end_date,
        MuavinDefteri.Eslendi == False,
        MuavinDefteri.Eslesme_Gerekli == True,
        MuavinDefteri.Referans_No.is_not(None)
    )
    opp_by_ref = defaultdict(list)
    for opp_id, opp_ref, opp_borc, opp_alacak in db.execute(stmt_opp).all():
        if opp_ref and opp_ref.strip():
            opp_by_ref[opp_ref.strip()].append({
                "ID": opp_id,
                "Borc": Decimal(str(opp_borc or 0)),
                "Alacak": Decimal(str(opp_alacak or 0)),
                "Referans_No": opp_ref.strip()
            })

    def _to_decimal(val) -> Decimal:
        if val is None or val == "":
            return Decimal("0.00")
        try:
            return Decimal(str(val))
        except Exception:
            return Decimal("0.00")

    groups_count = 0
    ids_to_exempt = set()
    ref_nos_to_close = set()

    for m_id, m_ref, m_borc, m_alacak in matched_recs:
        ref_no = (m_ref or "").strip()
        if not ref_no or ref_no not in opp_by_ref:
            continue

        borc_dec = _to_decimal(m_borc)
        alacak_dec = _to_decimal(m_alacak)
        is_giden = borc_dec > Decimal(0)
        target_amount = borc_dec if is_giden else alacak_dec

        opp_recs = opp_by_ref[ref_no]
        filtered_opp = []
        opp_sum = Decimal("0.00")

        for opp in opp_recs:
            if opp["ID"] in ids_to_exempt:
                continue
            o_borc = opp["Borc"]
            o_alacak = opp["Alacak"]

            if is_giden and o_alacak > Decimal(0) and o_borc == Decimal(0):
                filtered_opp.append(opp)
                opp_sum += o_alacak
            elif not is_giden and o_borc > Decimal(0) and o_alacak == Decimal(0):
                filtered_opp.append(opp)
                opp_sum += o_borc

        if filtered_opp and abs(opp_sum - target_amount) < Decimal("1000.00"):
            groups_count += 1
            for opp in filtered_opp:
                ids_to_exempt.add(opp["ID"])
                if opp.get("Referans_No"):
                    ref_nos_to_close.add(opp["Referans_No"][:30])

    affected_count = len(ids_to_exempt)

    # 3. Bulk UPDATE Muavin_Defteri in batches
    if ids_to_exempt:
        id_list = list(ids_to_exempt)
        for i in range(0, len(id_list), 500):
            chunk = id_list[i:i + 500]
            db.execute(
                update(MuavinDefteri)
                .where(MuavinDefteri.ID.in_(chunk))
                .values(Eslesme_Gerekli=False)
            )

    # 4. Close matching open Muavin_Eslesmeyenler in batches
    if ref_nos_to_close:
        ref_list = list(ref_nos_to_close)
        for i in range(0, len(ref_list), 500):
            chunk = ref_list[i:i + 500]
            db.execute(
                update(MuavinEslesmeyenler)
                .where(
                    MuavinEslesmeyenler.Referans_No.in_(chunk),
                    MuavinEslesmeyenler.Durum == 'Açık'
                )
                .values(Durum='Kapalı')
            )

    db.commit()
    return {"affected": affected_count, "groups": groups_count}



def get_muavin_eslesmeyenler(
    db: Session,
    donem: Optional[int] = None,
    eslesme_tur: Optional[str] = None,
    durum: Optional[str] = None
) -> List[dict]:
    """
    Compute unmatched source records LIVE from e_Fatura and Diger_Harcama.

    Logic:
      1. Collect Referans_No values from Muavin_Defteri where Eslendi=True for the period
         (these are already matched → exclude from unmatched list).
      2. Query e_Fatura for the period; exclude matched ones and excluded categories.
      3. Query Diger_Harcama for the period; exclude matched ones and excluded categories.
      4. For each unmatched source record, look up Muavin_Eslesmeyenler by (Eslesme_Tur, Referans_No)
         to retrieve user-set Durum and Aciklama.
    """
    import calendar
    from sqlalchemy import or_

    if not donem:
        return []

    donem_str = str(donem)
    if len(donem_str) == 6:
        year = int(donem_str[:4])
        month = int(donem_str[4:])
        yymm_donem = int(donem_str[2:])
    else:
        year = 2000 + int(donem_str[:2])
        month = int(donem_str[2:])
        yymm_donem = int(donem_str)

    start_date = date(year, month, 1)
    last_day = calendar.monthrange(year, month)[1]
    end_date = date(year, month, last_day)

    # 1. Collect matched Referans_No values from Muavin_Defteri (Eslendi=True)
    matched_stmt = select(MuavinDefteri.Referans_No).where(
        MuavinDefteri.Tarih >= start_date,
        MuavinDefteri.Tarih <= end_date,
        MuavinDefteri.Eslendi == True,
        MuavinDefteri.Referans_No.isnot(None)
    )
    matched_nos = {row[0].strip() for row in db.execute(matched_stmt).fetchall() if row[0]}

    # Pre-fetch all MuavinEslesmeyenler into a fast dict lookup (Eliminate N+1 queries)
    es_notes_stmt = select(MuavinEslesmeyenler)
    es_notes = db.scalars(es_notes_stmt).all()
    es_note_map = {(n.Eslesme_Tur, (n.Referans_No or '').strip()): n for n in es_notes}

    results = []

    # 2. Unmatched e_Fatura
    if not eslesme_tur or eslesme_tur == 'Fatura':
        stmt_ef = (
            select(EFatura)
            .outerjoin(Kategori, EFatura.Kategori_ID == Kategori.Kategori_ID)
            .where(
                EFatura.Donem == yymm_donem,
                or_(Kategori.Kategori_Adi.is_(None), Kategori.Kategori_Adi.notin_(['İptal Fatura', 'Bilgi']))
            )
        )
        ef_recs = db.scalars(stmt_ef).all()

        for ef in ef_recs:
            if ef.Fatura_Numarasi.strip() not in matched_nos:
                ref_no = (ef.Fatura_Numarasi or '').strip()[:30]
                # Look up user notes from pre-fetched map
                es_note = es_note_map.get(('Fatura', ref_no))
                rec_durum = es_note.Durum if es_note else 'Açık'
                rec_aciklama = es_note.Aciklama if (es_note and es_note.Aciklama) else (ef.Alici_Unvani or '')[:50]
                rec_id = es_note.ID if es_note else None

                if durum and rec_durum != durum:
                    continue

                results.append({
                    "ID": rec_id,
                    "Eslesme_Tur": "Fatura",
                    "Referans_No": ref_no,
                    "Referans_Tarih": ef.Fatura_Tarihi.isoformat() if ef.Fatura_Tarihi else "",
                    "Referans_Tutar": float(ef.Tutar) if ef.Tutar is not None else None,
                    "Durum": rec_durum,
                    "Aciklama": rec_aciklama,
                    "Kayit_Tarih": ""
                })

    # 3. Unmatched Diger_Harcama
    if not eslesme_tur or eslesme_tur == 'Fiş':
        stmt_dh = (
            select(DigerHarcama)
            .outerjoin(Kategori, DigerHarcama.Kategori_ID == Kategori.Kategori_ID)
            .where(
                DigerHarcama.Donem == yymm_donem,
                or_(Kategori.Kategori_Adi.is_(None), Kategori.Kategori_Adi != 'Harcama e-Fatura')
            )
        )
        dh_recs = db.scalars(stmt_dh).all()

        for dh in dh_recs:
            dh_ref = (dh.Belge_Numarasi or '').strip()
            if dh_ref and dh_ref not in matched_nos:
                ref_no = dh_ref[:30]
                es_note = es_note_map.get(('Fiş', ref_no))
                rec_durum = es_note.Durum if es_note else 'Açık'
                rec_aciklama = es_note.Aciklama if (es_note and es_note.Aciklama) else (dh.Alici_Adi or '')[:50]
                rec_id = es_note.ID if es_note else None

                if durum and rec_durum != durum:
                    continue

                results.append({
                    "ID": rec_id,
                    "Eslesme_Tur": "Fiş",
                    "Referans_No": ref_no,
                    "Referans_Tarih": dh.Belge_Tarihi.isoformat() if dh.Belge_Tarihi else "",
                    "Referans_Tutar": float(dh.Tutar) if dh.Tutar is not None else None,
                    "Durum": rec_durum,
                    "Aciklama": rec_aciklama,
                    "Kayit_Tarih": ""
                })

    # Sort: Durumu "Açık" olanlar üstte (0), "Kapalı" olanlar altta (1), ardından tarihe göre azalan
    results.sort(key=lambda r: (0 if r["Durum"] == "Açık" else 1, r["Referans_Tarih"] or ""), reverse=False)
    # Since we want date descending within each group:
    results.sort(key=lambda r: (0 if r["Durum"] == "Açık" else 1, -(int(r["Referans_Tarih"].replace("-", "")) if r.get("Referans_Tarih") else 0)))
    return results


def update_muavin_eslesmeyen_record(
    db: Session,
    record_id: Optional[int],
    durum: Optional[str] = None,
    aciklama: Optional[str] = None,
    eslesme_tur: Optional[str] = None,
    referans_no: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """
    Update Durum and/or Aciklama of a Muavin_Eslesmeyenler record.
    If record_id is None (no existing row), creates a new one using eslesme_tur + referans_no.
    Preserves default company/name description if not explicitly changed.
    Returns the updated record dictionary or None.
    """
    rec = None
    if record_id:
        stmt = select(MuavinEslesmeyenler).where(MuavinEslesmeyenler.ID == record_id)
        rec = db.scalar(stmt)
    
    if not rec and eslesme_tur and referans_no:
        # Upsert: find or create
        stmt = select(MuavinEslesmeyenler).where(
            MuavinEslesmeyenler.Eslesme_Tur == eslesme_tur,
            MuavinEslesmeyenler.Referans_No == referans_no[:30]
        )
        rec = db.scalar(stmt)
        if not rec:
            rec = MuavinEslesmeyenler(
                Eslesme_Tur=eslesme_tur,
                Referans_No=referans_no[:30],
                Durum=durum or 'Açık',
                Aciklama=(aciklama or '')[:50] if aciklama is not None else '',
                Kayit_Tarih=datetime.now()
            )
            db.add(rec)
            db.commit()
            db.refresh(rec)
            return {
                "ID": rec.ID,
                "Eslesme_Tur": rec.Eslesme_Tur,
                "Referans_No": rec.Referans_No,
                "Durum": rec.Durum,
                "Aciklama": rec.Aciklama
            }

    if not rec:
        return None

    if durum is not None:
        rec.Durum = durum
    if aciklama is not None:
        rec.Aciklama = aciklama[:50]

    db.commit()
    db.refresh(rec)
    return {
        "ID": rec.ID,
        "Eslesme_Tur": rec.Eslesme_Tur,
        "Referans_No": rec.Referans_No,
        "Durum": rec.Durum,
        "Aciklama": rec.Aciklama
    }




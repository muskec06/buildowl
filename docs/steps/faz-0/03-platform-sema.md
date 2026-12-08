# Faz 0 / 03 — Platform şeması

**Oku:** PROJECT.md bölüm 4 (ortak boyutlar), bölüm 5, bölüm 7 (yetkilendirme).

**Amaç:** core tabloları ve ilk Alembic göçü.

**Yapılacaklar**
- Org, Project, User, Role/Permission, ProjectMember, Party, CostCode (ağaç), Location (ağaç),
  WorkItem, AuditLog (yalnız ekleme).
- Ortak taban sınıf: id, org_id, created/updated (UTC), yumuşak silme yok.
- Tohum veri: 1 kuruluş, 1 proje, birimler (İnşaat / Mekanik / Elektrik), varsayılan oranlar.

**Bitti sayılır:** göç boş veritabanına uygulanır ve geri alınır; tohum komutu çalışır; testler yeşil; push.

**Kapsam dışı:** Giriş/oturum (Faz 1), belge altyapısı (Faz 1), modül tabloları.

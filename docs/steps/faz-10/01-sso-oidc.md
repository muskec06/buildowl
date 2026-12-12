# Faz 10 / 01 — Tek oturum açma (OpenID Connect)

**Oku:** PROJECT.md bölüm 8 (kimlik, `AuthProvider`); `buildowl/core/auth/provider.py`;
Faz 1 / 01 devir notu (yerel giriş, TOTP); docs/KURULUM.md.

**Amaç:** Firma kendi kimlik sağlayıcısıyla (Microsoft Entra, Google Workspace, Keycloak vb.)
BuildOwl'a girebilsin; yerel giriş yedek olarak kalsın.

**Yapılacaklar**
- `AuthProvider` arkasında OIDC istemcisi: authorization code + PKCE, `state`/`nonce`,
  imza ve `iss`/`aud`/süre doğrulaması (keşif belgesi + JWKS önbelleği); kütüphane seçimi
  DECISIONS'a (lisans uyumu).
- Ayarlar (org başına): issuer, client id, gizli anahtar (yalnız ortam değişkeni/.env; repoya
  girmez), izinli e-posta alanları, ilk girişte kullanıcı oluşturma (kapalı varsayılan, rolsüz).
- Eşleme e-posta üzerinden; devre dışı kullanıcı giremez; giriş/çıkış denetim kaydına gider.
- Web: giriş ekranında "<Sağlayıcı> ile giriş" düğmesi (ayar açıksa); i18n.
- Testler: sahte OIDC sunucusu (yerel, ağ yok) ile akış, bozuk imza/nonce/süre reddi.

**Bitti sayılır:** testler ve e2e yeşil; KURULUM.md'de OIDC ayarı anlatıldı.

**Kapsam dışı:** SAML, SCIM ile kullanıcı eşitleme. Gerçek sağlayıcı kaydı kullanıcıya sorulur
(dış hizmet kararı); adım onu beklemeden sahte sağlayıcıyla biter.

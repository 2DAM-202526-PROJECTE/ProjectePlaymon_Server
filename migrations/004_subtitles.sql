-- 004_subtitles.sql
-- Subtítols associats a vídeos de Playmon Originals.
-- Cada vídeo pot tenir múltiples idiomes; el VTT es guarda a Cloudinary (raw).

CREATE TABLE IF NOT EXISTS subtitles (
    id          BIGSERIAL PRIMARY KEY,
    video_id    BIGINT NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
    lang        TEXT   NOT NULL,
    label       TEXT,
    vtt_url     TEXT   NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_subtitles_video ON subtitles(video_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_subtitles_video_lang ON subtitles(video_id, lang);

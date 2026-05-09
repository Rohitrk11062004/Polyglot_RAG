from src.core.contracts import Chunk


def transcribe_audio_video_text(text: str, source: str) -> list[Chunk]:
    # Adapter placeholder for ASR segmentation/transcription pipeline.
    return [Chunk(text=f"Transcribed content: {text}", source=source, source_mode="doc")]


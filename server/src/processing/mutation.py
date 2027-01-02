import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import ValidationError

from activity.mutation import ActivityMutationService
from cases.models import Case
from cases.utils import assert_case_open
from colourcheck.mutation import ColourCheckMutationService
from correlation.service import CorrelationService
from evidence.files import make_playable_copy, probe_video, relative_path, safe_absolute_path
from evidence.models import Evidence, EvidenceKind, EvidenceStatus
from observations.mapper import spans_to_drafts
from observations.when import read_facts
from observations.models import Observation, ObservationSource
from registry.query import RegistryQueryService

from . import inference
from .models import ProcessingRun, RunOutcome
from .utils import BAGS, NotFailed, NothingReadable, failure_sentence, person_carrying

logger = logging.getLogger(__name__)

TEXT_KINDS = {EvidenceKind.STATEMENT, EvidenceKind.REPORT, EvidenceKind.NOTE, EvidenceKind.VEHICLE_INFO}


class ProcessingMutationService:
    @staticmethod
    def process(evidence_id) -> None:
        """Read one piece of evidence. Safe to run twice: a second run replaces, never adds."""
        with transaction.atomic():
            item = Evidence.objects.select_for_update().filter(id=evidence_id).first()
            if item is None or item.withdrawn_at is not None:
                return  # gone or withdrawn: nothing to do
            item.status = EvidenceStatus.PROCESSING
            item.status_message = ""
            item.save(update_fields=["status", "status_message"])
            run = ProcessingRun.objects.create(evidence=item, model_versions={**settings.MODEL_VERSIONS, **RegistryQueryService.run_versions()})

        try:
            drafts, details = ProcessingMutationService._read(item)  # the slow part, outside any transaction
        except Exception as error:  # one file failing never stops the others
            with transaction.atomic():
                run.outcome = RunOutcome.FAILED
                run.finished_at = timezone.now()
                run.details = {"error": f"{type(error).__name__}: {error}"[:500]}
                run.save(update_fields=["outcome", "finished_at", "details"])
                Evidence.objects.filter(id=item.id).update(
                    status=EvidenceStatus.FAILED, status_message=failure_sentence(error)
                )
            return

        read_text = details.pop("read_text", None)  # only for a photo of a paper statement
        facts = details.get("facts", {})
        with transaction.atomic():
            Evidence.objects.select_for_update().get(id=item.id)
            if read_text is not None:
                Evidence.objects.filter(id=item.id).update(text=read_text)  # the original picture is never changed
            Observation.objects.filter(evidence_id=item.id).delete()  # the same result however many runs
            ProcessingMutationService._save(item, run, drafts, facts)
            run.outcome = RunOutcome.SUCCEEDED
            run.finished_at = timezone.now()
            run.observation_count = len(drafts)
            run.details = details
            run.save(update_fields=["outcome", "finished_at", "observation_count", "details"])
            extra = {"playable_path": details["playable_path"]} if item.kind == EvidenceKind.VIDEO else {}
            if item.kind in TEXT_KINDS:
                extra["facts"] = facts  # what the statement says about time and place
            Evidence.objects.filter(id=item.id).update(
                status=EvidenceStatus.READY, status_message=details.get("message", ""), **extra
            )
            try:  # checks people made on the old reading find their items again
                with transaction.atomic():
                    ColourCheckMutationService.reattach(item.id)
            except Exception:
                logger.exception("Giving colour checks back failed for evidence %s", item.id)
            try:  # links are an extra: if looking for them fails, the reading itself is still saved
                with transaction.atomic():
                    CorrelationService.refresh(item.case_id)  # new or changed evidence can make new links
            except Exception:
                logger.exception("Looking for links failed for case %s", item.case_id)
            ActivityMutationService.record(
                None, "evidence.processed", "evidence", item.id,
                f"Read {item.kind.replace('_', ' ')} evidence: {len(drafts)} observations", case_id=item.case_id,
            )
        if item.kind in (EvidenceKind.VIDEO, EvidenceKind.IMAGE):
            try:  # numbers for search by sentence are an extra, made after the reading is saved
                from search.embedding import index_people

                index_people(item.id)
            except Exception:
                logger.exception("Making search numbers failed for evidence %s", item.id)

    @staticmethod
    def _read(item: Evidence):
        if item.kind in TEXT_KINDS:
            text, extra = item.text, {}
            if item.kind == EvidenceKind.STATEMENT and item.file_path.lower().endswith((".jpg", ".png")):
                text = inference.read_picture_text(str(safe_absolute_path(item.file_path)))
                if not text.strip():
                    raise NothingReadable()
                extra = {
                    "read_text": text,
                    "message": "The words were read from the picture by the computer. Check them against the paper.",
                }
            spans = inference.read_statement(text)
            drafts, unmapped = spans_to_drafts(text, spans)
            facts = read_facts(text, spans, item.case.incident_start)
            return drafts, {"spans_found": len(spans), "not_tracked": unmapped, "facts": facts, **extra}
        if item.kind == EvidenceKind.IMAGE:
            result = inference.detect_picture(str(safe_absolute_path(item.file_path)))
            return result, {"detections": len(result["detections"]), "image_size": [result["width"], result["height"]]}
        if item.kind == EvidenceKind.VIDEO:
            source = safe_absolute_path(item.file_path)
            relative = relative_path(item.case_id, item.id, "play.mp4")
            make_playable_copy(source, safe_absolute_path(relative), probe_video(source).codec)
            result = inference.read_video(str(source))  # the slow part: frames, detection, tracking
            tracks = result["tracks"]
            report = result.get("colour_report", {})
            notes = []
            if not item.recorded_at:
                notes.append("This video has no recording time, so it can be searched but is left out of the timeline.")
            if report.get("monochrome"):
                notes.append("This video is black and white, so colours are unknown.")
            return tracks, {
                "playable_path": relative, "message": " ".join(notes),
                "frames_read": result["frames_read"], "tracks": len(tracks), "colour_report": report,
            }
        raise ValueError(f"No reader for {item.kind} yet.")

    @staticmethod
    def _save(item: Evidence, run: ProcessingRun, drafts, facts=None) -> None:
        if item.kind == EvidenceKind.VIDEO:
            ProcessingMutationService._save_video(item, run, drafts)
            return
        if item.kind in TEXT_KINDS:
            # With exactly one time in the statement, everything it describes happened then. With several,
            # we cannot tell which belongs to which, so nothing is stamped (it is never guessed).
            times = (facts or {}).get("times", [])
            one = times[0] if len(times) == 1 else None
            Observation.objects.bulk_create(
                Observation(
                    case_id=item.case_id, evidence=item, run=run, source=ObservationSource.TEXT,
                    object_class=d.object_class, attributes=d.attributes, confidence=d.confidence,
                    text_start=d.text_start, text_end=d.text_end, is_negated=d.is_negated,
                    is_uncertain=d.is_uncertain,
                    starts_at=parse_datetime(one["from"]) if one else None,
                    ends_at=parse_datetime(one["to"]) if one else None,
                    time_is_approximate=bool(one and (one["approximate"] or one["assumed_date"] or one["assumed_half_day"])),
                )
                for d in drafts
            )
            return
        # A picture: one observation per box. A bag sitting on a person is attached to that person.
        rows, people = [], {}
        for index, d in enumerate(drafts["detections"]):
            x1, y1, x2, y2 = d["box"]
            observation = Observation(
                case_id=item.case_id, evidence=item, run=run, source=ObservationSource.IMAGE,
                object_class=d["object_class"], attributes=d.get("colours", {}),
                confidence=min(1.0, max(0.0, d["confidence"])),
                box={"x1": x1, "y1": y1, "x2": x2, "y2": y2, "width": drafts["width"], "height": drafts["height"]},
                starts_at=item.recorded_at, ends_at=item.recorded_at, camera_id=item.camera_id,
            )
            rows.append(observation)
            if d["object_class"] == "person":
                people[index] = d["box"]
        for index, d in enumerate(drafts["detections"]):
            if d["object_class"] in BAGS:
                owner = person_carrying(d["box"], people)
                if owner is not None:
                    rows[index].parent = rows[owner]
        people_rows = [r for r in rows if r.object_class == "person"]
        Observation.objects.bulk_create(people_rows)  # people first, so bags can point at them
        Observation.objects.bulk_create([r for r in rows if r.object_class != "person"])

    @staticmethod
    def _save_video(item: Evidence, run: ProcessingRun, tracks: list) -> None:
        """One observation per track, never one per frame. Real time = recorded at + the camera's
        clock correction + the position in the video."""
        correction = item.camera.clock_correction_seconds if item.camera_id else 0

        def moment(seconds):
            if item.recorded_at is None:
                return None  # no recording time: searchable, but not on the timeline
            return item.recorded_at + timedelta(seconds=correction + seconds)

        rows = {}
        for t in tracks:
            attributes = {"direction": {"value": t["direction"], "confidence": 1.0}, **t.get("colours", {})}
            rows[t["track_id"]] = Observation(
                case_id=item.case_id, evidence=item, run=run, source=ObservationSource.VIDEO,
                object_class=t["object_class"], attributes=attributes,
                confidence=min(1.0, max(0.0, t["confidence"])),
                starts_at=moment(t["start"]), ends_at=moment(t["end"]), camera_id=item.camera_id,
                box={"width": t["width"], "height": t["height"], "samples": t["samples"],
                     "video_start": t["start"], "video_end": t["end"]},
            )
        for t in tracks:
            if t["holder"] in rows:
                rows[t["track_id"]].parent = rows[t["holder"]]
        Observation.objects.bulk_create([r for r in rows.values() if r.parent is None])
        Observation.objects.bulk_create([r for r in rows.values() if r.parent is not None])

    @staticmethod
    def retry(actor_id, case, evidence_id) -> Evidence:
        with transaction.atomic():
            item = Evidence.objects.select_for_update().get(id=evidence_id, case_id=case.id)
            if item.withdrawn_at is not None:
                raise ValidationError({"detail": "This evidence is withdrawn."})
            if item.status not in (EvidenceStatus.FAILED, EvidenceStatus.READY):
                raise NotFailed()  # only finished evidence can be read again
            item.status = EvidenceStatus.QUEUED
            item.status_message = ""
            item.save(update_fields=["status", "status_message"])
            ActivityMutationService.record(
                actor_id, "evidence.retried", "evidence", item.id,
                f"Read evidence again in case {case.reference}", case_id=case.id,
            )
            queue_processing(item.id)
        return item

    @staticmethod
    def edit_details(actor_id, case, evidence_id, data: dict) -> Evidence:
        """Change the details of evidence: its name, witness label, camera and recording time.
        The file itself is never changed. A new camera or time means the video or picture is read again,
        because its times are worked out when it is read."""
        from evidence.models import Camera

        with transaction.atomic():
            locked = Case.objects.select_for_update().get(id=case.id)
            assert_case_open(locked)
            item = Evidence.objects.select_for_update().get(id=evidence_id, case_id=case.id)
            if item.withdrawn_at is not None:
                raise ValidationError({"detail": "This evidence is withdrawn."})
            has_time = item.kind in (EvidenceKind.VIDEO, EvidenceKind.IMAGE)
            fields, reread = [], False
            if "title" in data:
                title = data["title"].strip()
                if not title:
                    raise ValidationError({"detail": "Give it a name."})
                item.title = title
                fields.append("title")
            if "witness_label" in data:
                if item.kind != EvidenceKind.STATEMENT:
                    raise ValidationError({"detail": "Only a statement has a witness label."})
                label = data["witness_label"].strip()
                if not label:
                    raise ValidationError({"detail": "Give the statement a witness label, like 'Witness 1'. Never a real name."})
                item.witness_label = label
                fields.append("witness_label")
            if "recorded_at" in data:
                if not has_time:
                    raise ValidationError({"detail": "Only a video or a picture has a recording time. A statement takes its date from the case."})
                if data["recorded_at"] != item.recorded_at:
                    item.recorded_at, reread = data["recorded_at"], True
                    fields.append("recorded_at")
            if "camera_id" in data:
                if not has_time:
                    raise ValidationError({"detail": "Only a video or a picture comes from a camera."})
                camera_id = data["camera_id"]
                if camera_id is None and item.kind == EvidenceKind.VIDEO:
                    raise ValidationError({"detail": "A video must come from a camera."})
                if camera_id is not None and not Camera.objects.filter(id=camera_id, case_id=case.id).exists():
                    raise ValidationError({"detail": "That camera is not in this case."})
                if camera_id != item.camera_id:
                    item.camera_id, reread = camera_id, True
                    fields.append("camera")
            if not fields:
                return item
            if reread:
                if item.status not in (EvidenceStatus.FAILED, EvidenceStatus.READY):
                    raise ValidationError({"detail": "Wait until it has finished being read, then change the camera or time."})
                item.status = EvidenceStatus.QUEUED
                item.status_message = ""
                fields += ["status", "status_message"]
            item.save(update_fields=fields)
            ActivityMutationService.record(
                actor_id, "evidence.edited", "evidence", item.id,
                f"Edited the details of {item.kind} evidence in case {case.reference}", case_id=case.id,
            )
            if reread:
                queue_processing(item.id)
        return item


def queue_processing(evidence_id) -> None:
    """Send the job to the worker only after the database change is saved."""
    from .tasks import process_evidence

    transaction.on_commit(lambda: process_evidence.delay(str(evidence_id)))

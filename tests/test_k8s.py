from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "deploy" / "k8s" / "prod" / "deckprism.yaml"
GITLAB = ROOT / ".gitlab-ci.yml"


def test_cluster_stages_access_url_off_secret_mount() -> None:
    text = MANIFEST.read_text(encoding="utf-8")
    assert "stage-secret" in text
    assert "value: /tmp/deckprism/access-url" in text
    assert "value: /run/secrets/deckprism/access-url" in text
    assert "initContainers:" in text
    assert "fsGroup: 65534" in text
    gitlab = GITLAB.read_text(encoding="utf-8")
    assert "set image" not in gitlab
    assert "deckprism-apply.yaml" in gitlab
    assert "harbor.dataknife.net/library/deckprism:latest" in gitlab

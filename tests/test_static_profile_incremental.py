"""Static Profile 增量生成回归：重建时未变条目文件不得重写（保留 mtime），
变化条目重写，消失条目删除。此前实现是整目录 rmtree 全量重建。
"""

import json
import os

from .ott_adapter_test_helpers import OttAdapterTest

_SENTINEL = 1_000_000_000  # 2001-09-09，明显区别于真实构建时间


class StaticProfileIncrementalTest(OttAdapterTest):
    def _entry_files_by_source(self) -> dict[str, object]:
        entries_dir = self.data_dir / "entries"
        result = {}
        for path in sorted(entries_dir.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            result[data["source_key"]] = path
        return result

    def _freeze_mtimes(self):
        for path in (self.data_dir / "entries").glob("*.json"):
            os.utime(path, (_SENTINEL, _SENTINEL))

    def test_rebuild_is_incremental(self):
        self._write_content("alpha", [{"title": "A", "content": "alpha text"}])
        self._write_content("beta", [{"title": "B", "content": "beta text"}])
        self._rebuild_index()

        files = self._entry_files_by_source()
        self.assertEqual(set(files), {"alpha", "beta"})
        self._freeze_mtimes()

        # 只改 beta 的内容后重建：beta 重写、alpha 保持不动
        self._write_content("beta", [{"title": "B", "content": "beta text v2"}])
        self._rebuild_index()
        files = self._entry_files_by_source()
        self.assertEqual(set(files), {"alpha", "beta"})
        self.assertEqual(int(files["alpha"].stat().st_mtime), _SENTINEL)
        self.assertNotEqual(int(files["beta"].stat().st_mtime), _SENTINEL)
        beta_data = json.loads(files["beta"].read_text(encoding="utf-8"))
        self.assertEqual(beta_data["content"], "beta text v2")

        # 删除 alpha 的内容文件后重建：其条目文件应被清掉
        (self.data_dir / "content" / "alpha.json").unlink()
        self._rebuild_index()
        files = self._entry_files_by_source()
        self.assertEqual(set(files), {"beta"})

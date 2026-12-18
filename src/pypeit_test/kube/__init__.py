"""
Write the Kubernetes jobs that run on Nautilus: ``pypeit_test kube devsuite`` (the tests)
and ``pypeit_test kube mirror`` (the update of the S3 mirror of ``RAW_DATA``).

The package also holds ``rclone.conf``, the ``rclone`` remotes the mirror job uses.
``tools/mirror_raw_data`` reads it from a checkout without importing PypeIt, so this
module must import nothing.
"""

from collections.abc import AsyncIterator

from dishka import Provider, Scope, provide

from app.application.ports.object_storage import ProfileObjectStorage
from app.core.settings.object_storage import ObjectStorageSettings
from app.infrastructure.object_storage import object_storage_connection


class ObjectStorageProvider(Provider):
    @provide(scope=Scope.APP)
    async def objects(
        self, settings: ObjectStorageSettings
    ) -> AsyncIterator[ProfileObjectStorage]:
        async with object_storage_connection(settings) as objects:
            yield objects

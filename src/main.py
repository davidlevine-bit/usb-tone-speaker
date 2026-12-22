import asyncio

from viam.components.generic import Generic
from viam.module.module import Module

from tone_speaker import ToneSpeaker


async def main():
    module = Module.from_args()
    module.add_model_from_registry(Generic.API, ToneSpeaker.MODEL)
    await module.start()


if __name__ == "__main__":
    asyncio.run(main())

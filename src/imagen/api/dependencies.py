from typing import Annotated

from fastapi import Depends, Request

from imagen.common.repositories.image import ImageRepo
from imagen.generation.generator import Generator


def get_images(request: Request) -> ImageRepo:
    images: ImageRepo = request.app.state.images
    return images


def get_generator(request: Request) -> Generator:
    generator: Generator = request.app.state.generator
    return generator


ImagesDep = Annotated[ImageRepo, Depends(get_images)]
GeneratorDep = Annotated[Generator, Depends(get_generator)]

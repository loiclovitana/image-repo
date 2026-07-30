from typing import Annotated

from fastapi import Depends, Request

from imagen.common.repositories.image import ImageRepo


def get_images(request: Request) -> ImageRepo:
    images: ImageRepo = request.app.state.images
    return images


ImagesDep = Annotated[ImageRepo, Depends(get_images)]

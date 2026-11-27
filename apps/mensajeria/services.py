from django.core.mail import send_mail
from django.conf import settings
import os


def enviar_email(destinatario, asunto, contenido_html):
    try:
        enviados = send_mail(
            subject=asunto,
            message = '',
            html_message=contenido_html,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[destinatario],
            fail_silently=False
        )
        return enviados == 1
    except Exception as e:
        print(f"error al enviar email: {e}")
        return False
    




import os
import uuid

from PIL import Image, UnidentifiedImageError
from django.conf import settings


class FileService:

    FORMATOS_PERMITIDOS = {'JPEG', 'PNG', 'WEBP'}
    TAMAÑO_MAXIMO = 5 * 1024 * 1024  # 5 MB

    @staticmethod
    def get_profile_photo_path(filename):
        file_path = os.path.join(
            settings.STORAGE_NFS_PATH,
            'uploads',
            'profile-photos',
            filename
        )

        if os.path.exists(file_path):
            return file_path

        return None

    @staticmethod
    def save_image(image_file, folder):
        if image_file.size > FileService.TAMAÑO_MAXIMO:
            raise ValueError('La imagen no debe superar los 5 MB.')

        try:
            with Image.open(image_file) as image:

                if image.format not in FileService.FORMATOS_PERMITIDOS:
                    raise ValueError(
                        'Solo se permiten imágenes JPG, JPEG, PNG y WebP.'
                    )

                image.verify()

            image_file.seek(0)

            with Image.open(image_file) as image:
                image.load()

                # Evitar imágenes animadas.
                if getattr(image, 'is_animated', False):
                    raise ValueError('No se permiten imágenes animadas.')

                image = image.convert('RGB')

                filename = f'{uuid.uuid4().hex}.webp'

                directory = os.path.join(
                    settings.STORAGE_NFS_PATH,
                    'uploads',
                    folder
                )

                os.makedirs(directory, exist_ok=True)

                file_path = os.path.join(directory, filename)

                image.save(
                    file_path,
                    format='WEBP',
                    quality=80,
                    method=6
                )

                return filename

        except (UnidentifiedImageError, OSError):
            raise ValueError('El archivo enviado no es una imagen válida.')

    @staticmethod
    def delete_profile_photo(filename):
        if not filename:
            return

        file_path = FileService.get_profile_photo_path(filename)

        if file_path and os.path.isfile(file_path):
            os.remove(file_path)
    
    @staticmethod
    def get_image_path(filename, folder):
        file_path = os.path.join(
            settings.STORAGE_NFS_PATH,
            'uploads',
            folder,
            filename
        )

        if os.path.exists(file_path):
            return file_path

        return None


    @staticmethod
    def delete_image(filename, folder):
        if not filename:
            return

        file_path = FileService.get_image_path(filename, folder)

        if file_path and os.path.isfile(file_path):
            os.remove(file_path)
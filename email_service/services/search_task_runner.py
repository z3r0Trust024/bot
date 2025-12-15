#email_service/services/search_task_runner.py

""" 
SearchTaskRunner

Exécuteur d'une Task de type SEARCH.

Responsabilité :
- exécuter UNE recherche ponctuelle d'emails
- déléguer la logique IMAP à EmailAPI (code existant)
- mettre à jour l'état de la Task

Aucune logique FastAPI ici. 
""" 
from email_service.models.task import Task, TaskStatus
from email_service.api.routes import EmailAPI
from email_service.repository.task_repository import TaskRepository

class SearchTaskRunner:
    def __init__(self, email_api: EmailAPI, task_repository: TaskRepository):
        self.email_api = email_api
        self.task_repository = task_repository

    def run(self, task: Task) -> None:
        try:
            params = task.params or {}
            from_domain = params.get("from_domain")
            folder = params.get("folder")

            self.email_api.sync_emails(from_domain, folder)

            self.task_repository.update_status(task.task_id, TaskStatus.COMPLETED)
        except Exception as e:
            self.task_repository.update_status(task.task_id, TaskStatus.FAILED)
            raise
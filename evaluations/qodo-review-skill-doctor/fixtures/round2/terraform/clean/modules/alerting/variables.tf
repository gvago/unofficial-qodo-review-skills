variable "name" {
  description = "Name of the alerts topic."
  type        = string
}

variable "emails" {
  description = "Addresses subscribed to the topic."
  type        = set(string)
  default     = []
}

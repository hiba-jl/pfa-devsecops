{{- define "minitickets.image" -}}
{{- if .Values.image.digest -}}
{{ .Values.image.repository }}@{{ .Values.image.digest }}
{{- else -}}
{{ .Values.image.repository }}:{{ required "image.tag ou image.digest est obligatoire" .Values.image.tag }}
{{- end -}}
{{- end -}}

{{- define "minitickets.appEnv" -}}
- name: SECRET_KEY
  valueFrom:
    secretKeyRef: {name: {{ .Values.secret }}, key: SECRET_KEY}
- name: DB_PASSWORD
  valueFrom:
    secretKeyRef: {name: {{ .Values.secret }}, key: DB_PASSWORD}
- name: DATABASE_URL
  value: postgresql://tickets:$(DB_PASSWORD)@{{ .Release.Name }}-db:5432/tickets
{{- end -}}

{{- define "minitickets.conteneurSecurise" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
capabilities:
  drop: [ALL]
{{- end -}}
